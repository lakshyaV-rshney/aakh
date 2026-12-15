"""
generate_audio.py
Generates morning briefing MP3s using Gemini TTS (matching the Manim studio pipeline)
with -14 LUFS broadcast mastering and automatic per-voice fallback to edge-tts.
Writes -> docs/audio/morning_{voice}.mp3
"""

import argparse
import asyncio
import base64
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
import wave
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import edge_tts
import yaml

PROJECT_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = PROJECT_ROOT / "config" / "sources.yaml"
DATA_PATH = PROJECT_ROOT / "docs" / "data" / "data.json"
AUDIO_DIR = PROJECT_ROOT / "docs" / "audio"

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash-preview-tts"
DEFAULT_DIRECTIVE = "Speak warmly, clearly, and concisely like an engaging tech morning-briefing host:"
AUDIO_FILTER = (
    "highpass=f=85,"
    "acompressor=threshold=-18dB:ratio=3:attack=5:release=80,"
    "loudnorm=I=-14:TP=-1.0:LRA=7"
)


def build_script(data: dict) -> str:
    """Build the spoken morning briefing script from aggregated dashboard JSON."""
    lines = []
    date_label = data.get("date_label", "today")
    wotd = data.get("word_of_day", {})

    lines.append(f"Good morning. It's {date_label}.")
    lines.append("Here is your Aakh briefing.")
    lines.append("")

    if wotd.get("word"):
        lines.append(f"Word of the day: {wotd['word']}.")
        if wotd.get("part_of_speech"):
            lines.append(f"{wotd['part_of_speech']}.")
        if wotd.get("definition"):
            lines.append(f"{wotd['definition']}")
        lines.append("")

    hot = data.get("hot_topics", [])
    if hot:
        lines.append("Hot for you today.")
        lines.append("")
        for i, topic in enumerate(hot[:4], 1):
            lines.append(f"Number {i}. {topic.get('title', '')}.")
            if topic.get("big_question"):
                lines.append(topic["big_question"])
            if topic.get("description"):
                lines.append(topic["description"])
            lines.append("")

    comps = data.get("competitions", [])
    if comps:
        c = comps[0]
        lines.append(f"One competition: {c['title']}. Deadline: {c.get('deadline', 'check the link')}.")
        lines.append("")

    repos = data.get("repos", [])
    if repos:
        lines.append("Two repos rising on GitHub.")
        for repo in repos[:2]:
            name = repo["name"].split("/")[-1].replace("-", " ").replace("_", " ")
            desc = repo.get("description", "")
            lines.append(f"{name}. {desc[:100]}. {repo.get('stars', 0):,} stars.")
        lines.append("")

    lines.append("That's your briefing. Have a good day.")
    return "\n".join(lines)


def find_ffmpeg() -> Optional[str]:
    """Locate ffmpeg binary across PATH and standard Windows user locations."""
    found = shutil.which("ffmpeg")
    if found:
        return found
    for candidate in (
        Path.home() / ".local" / "bin" / "ffmpeg.exe",
        Path("C:/ffmpeg/bin/ffmpeg.exe"),
        Path.home() / "scoop" / "shims" / "ffmpeg.exe",
    ):
        if candidate.exists():
            return str(candidate)
    return None


def load_gemini_keys() -> List[Tuple[str, str]]:
    """Load deduplicated Gemini API keys from .env and environment variables."""
    try:
        from dotenv import load_dotenv

        env_path = PROJECT_ROOT / ".env"
        if env_path.exists():
            load_dotenv(env_path, override=False)
    except ImportError:
        pass

    candidates = ["GEMINI_API_KEY"] + [f"GEMINI_API_KEY_{i}" for i in range(1, 21)]
    seen = set()
    keys: List[Tuple[str, str]] = []
    for name in candidates:
        val = (os.environ.get(name) or "").strip()
        if val and "xxxx" not in val and val not in seen:
            seen.add(val)
            keys.append((name, val))
    return keys


def _write_pcm_as_wav(raw_bytes: bytes, mime_type: str, out_wav: Path) -> None:
    """Write RIFF WAV directly or wrap raw L16 PCM bytes with an accurate WAV header."""
    if raw_bytes[:4] == b"RIFF":
        out_wav.write_bytes(raw_bytes)
        return

    sample_rate = 24000
    for part in mime_type.split(";"):
        part = part.strip()
        if part.startswith("rate="):
            try:
                sample_rate = int(part.split("=", 1)[1])
            except ValueError:
                pass

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(raw_bytes)


def _discover_tts_model(client: Any, current_model: str) -> Optional[str]:
    """Query Gemini models endpoint to auto-migrate if a preview TTS model deprecates."""
    try:
        names = [m.name.split("/")[-1] for m in client.models.list() if getattr(m, "name", None)]
        tts_models = [n for n in names if "tts" in n.lower() and n != current_model]
        flash_tts = [n for n in tts_models if "flash" in n.lower()]
        return flash_tts[-1] if flash_tts else (tts_models[-1] if tts_models else None)
    except Exception:
        return None


class GeminiKeyPool:
    """Thread-safe key & model pool so dead/exhausted keys are skipped across concurrent voices."""

    def __init__(self, clients: List[Tuple[str, Any]], initial_model: str) -> None:
        self.clients = clients
        self._model = initial_model
        self._bad_keys: set[str] = set()
        self._lock = threading.Lock()

    def get_model(self) -> str:
        with self._lock:
            return self._model

    def set_model(self, model: str) -> None:
        with self._lock:
            self._model = model

    def mark_bad(self, key_name: str) -> None:
        with self._lock:
            self._bad_keys.add(key_name)

    def has_other_active_keys(self, key_name: str) -> bool:
        with self._lock:
            return any(k != key_name and k not in self._bad_keys for k, _ in self.clients)

    def rotated_clients(self, start_idx: int) -> List[Tuple[str, Any]]:
        with self._lock:
            n = len(self.clients)
            if n == 0:
                return []
            offset = start_idx % n
            ordered = self.clients[offset:] + self.clients[:offset]
            return [(k, c) for k, c in ordered if k not in self._bad_keys]


def synthesize_gemini_to_wav(
    script: str,
    voice_cfg: dict,
    out_wav: Path,
    pool: GeminiKeyPool,
    types_mod: Any,
    voice_idx: int = 0,
) -> bool:
    """Synthesize briefing via Gemini TTS with quota/error rotation across project keys."""
    gemini_voice = voice_cfg.get("gemini_voice", "Kore")
    directive = voice_cfg.get("gemini_directive", DEFAULT_DIRECTIVE)
    prompt = f"{directive}\n\n{script}"

    for key_name, client in pool.rotated_clients(voice_idx):
        last_err = None
        for attempt in range(2):
            model = pool.get_model()
            try:
                resp = client.models.generate_content(
                    model=model,
                    contents=prompt,
                    config=types_mod.GenerateContentConfig(
                        response_modalities=["AUDIO"],
                        speech_config=types_mod.SpeechConfig(
                            voice_config=types_mod.VoiceConfig(
                                prebuilt_voice_config=types_mod.PrebuiltVoiceConfig(
                                    voice_name=gemini_voice
                                )
                            )
                        ),
                    ),
                )
                inline = resp.candidates[0].content.parts[0].inline_data
                raw_data = inline.data
                if isinstance(raw_data, str):
                    raw_data = base64.b64decode(raw_data)
                mime = getattr(inline, "mime_type", "") or "audio/L16;rate=24000"
                tmp = out_wav.with_suffix(".tmp.wav")
                _write_pcm_as_wav(raw_data, mime, tmp)
                if tmp.stat().st_size > 200:
                    tmp.replace(out_wav)
                    return True
            except Exception as exc:
                last_err = exc
                msg = str(exc)
                low = msg.lower()
                if "api_key_invalid" in low or "permission_denied" in low or "403" in msg or "401" in msg:
                    print(f"    [Gemini Auth] {key_name} rejected ({type(exc).__name__}); dropping key.")
                    pool.mark_bad(key_name)
                    break
                if ("404" in msg or "not_found" in low) and "model" in low:
                    alt = _discover_tts_model(client, model)
                    if alt:
                        print(f"    [Gemini Model] '{model}' unavailable; migrating to '{alt}'.")
                        pool.set_model(alt)
                        continue
                if "429" in msg or "resource_exhausted" in low or "quota" in low:
                    is_daily = "perday" in low or "per_day" in low or "generaterequestsperday" in low
                    if is_daily:
                        print(f"    [Gemini Quota] {key_name} daily quota exhausted; dropping key.")
                        pool.mark_bad(key_name)
                        break
                    if attempt == 1:
                        print(f"    [Gemini Quota] {key_name} rate-limited; rotating key.")
                        break
                    wait_sec = 2.0 if pool.has_other_active_keys(key_name) else 4.0
                    print(f"    [Gemini RPM] Retry {attempt + 1}/2 on {key_name} in {wait_sec:.0f}s")
                    time.sleep(wait_sec)
                else:
                    if attempt == 1:
                        print(f"    [Gemini] Skipping {key_name} after retries ({last_err}).")
                        break
                    print(f"    [Gemini Retry] {attempt + 1}/2 on {key_name} ({type(exc).__name__})")
                    time.sleep(1.5)

    return False


async def synthesize_edge_to_mp3(script: str, voice_id: str, out_mp3: Path) -> bool:
    """Synthesize briefing via Microsoft Edge neural TTS; returns False on persistent failure."""
    last_err = None
    for attempt in range(3):
        try:
            tmp = out_mp3.with_suffix(".tmp.mp3")
            communicate = edge_tts.Communicate(script, voice_id)
            await communicate.save(str(tmp))
            if tmp.stat().st_size > 200:
                tmp.replace(out_mp3)
                return True
        except Exception as exc:
            last_err = exc
            await asyncio.sleep(1.0 * (attempt + 1))
    print(f"  ! [edge-tts failed] voice={voice_id}: {last_err}")
    return False


def master_to_mp3(src_audio: Path, dst_mp3: Path, ffmpeg_bin: str) -> None:
    """Apply studio -14 LUFS broadcast chain and encode 48 kHz stereo MP3."""
    dst_mp3.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst_mp3.with_suffix(".master.tmp.mp3")
    subprocess.run(
        [
            ffmpeg_bin, "-y", "-i", str(src_audio),
            "-af", AUDIO_FILTER,
            "-ar", "48000", "-ac", "2",
            "-c:a", "libmp3lame", "-b:a", "192k",
            str(tmp),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    tmp.replace(dst_mp3)


async def generate_all(
    script: str,
    voices: List[dict],
    tts_engine: str,
    gemini_model: str,
    rpm_delay: float,
    ffmpeg_bin: Optional[str],
) -> None:
    """Generate all configured voice tracks concurrently using Gemini first, then Edge-TTS fallback."""
    AUDIO_DIR.mkdir(parents=True, exist_ok=True)
    clients: List[Tuple[str, Any]] = []
    types_mod = None
    initial_model = os.environ.get("GEMINI_TTS_MODEL") or gemini_model or DEFAULT_GEMINI_MODEL

    if tts_engine in ("auto", "gemini"):
        key_entries = load_gemini_keys()
        if key_entries and ffmpeg_bin:
            try:
                from google import genai
                from google.genai import types

                clients = [
                    (name, genai.Client(api_key=val, http_options={"api_version": "v1beta"}))
                    for name, val in key_entries
                ]
                types_mod = types
                print(
                    f"  -> Gemini TTS pool: {len(clients)} key(s) "
                    f"({', '.join(k for k, _ in clients)}), model={initial_model}"
                )
            except ImportError as exc:
                print(f"  -> google-genai unavailable ({exc}); falling back to edge-tts.")
        elif key_entries and not ffmpeg_bin:
            print("  -> ffmpeg not found (needed for Gemini PCM->MP3); falling back to edge-tts.")
        else:
            print("  -> No GEMINI_API_KEY configured; falling back to edge-tts.")

    pool = GeminiKeyPool(clients, initial_model)
    max_gemini_workers = min(len(voices), max(1, len(clients)))

    async def _run_gemini_voice(idx: int, v: dict, tmp_dir: Path, sem: asyncio.Semaphore) -> Optional[dict]:
        out_mp3 = AUDIO_DIR / v["file"]
        raw_wav = tmp_dir / f"{out_mp3.stem}.raw.wav"
        async with sem:
            ok = await asyncio.to_thread(synthesize_gemini_to_wav, script, v, raw_wav, pool, types_mod, idx)
            if ok and max_gemini_workers == 1 and idx < len(voices) - 1 and rpm_delay > 0:
                await asyncio.sleep(rpm_delay)
        if ok and ffmpeg_bin:
            await asyncio.to_thread(master_to_mp3, raw_wav, out_mp3, ffmpeg_bin)
            print(f"  ok [gemini:-14LUFS] {v['file']} ({v.get('gemini_voice', 'Kore')})")
            return None
        print(f"  ! [fallback->edge] Gemini unavailable for {v['file']}; queueing edge-tts.")
        return v

    async def _run_edge_voice(v_cfg: dict, tmp_dir: Path) -> None:
        out_mp3 = AUDIO_DIR / v_cfg["file"]
        raw_mp3 = tmp_dir / f"{out_mp3.stem}.edge.mp3"
        ok = await synthesize_edge_to_mp3(script, v_cfg["voice"], raw_mp3)
        if not ok:
            print(f"  ! [kept previous] {v_cfg['file']} skipped so nightly data commit proceeds.")
            return
        if ffmpeg_bin:
            await asyncio.to_thread(master_to_mp3, raw_mp3, out_mp3, ffmpeg_bin)
            tag = "edge:-14LUFS"
        else:
            shutil.copy2(raw_mp3, out_mp3)
            tag = "edge:raw"
        print(f"  ok [{tag}] {v_cfg['file']} ({v_cfg['voice']})")

    with tempfile.TemporaryDirectory() as tmp_dir_str:
        tmp_dir = Path(tmp_dir_str)

        if clients and tts_engine in ("auto", "gemini"):
            sem = asyncio.Semaphore(max_gemini_workers)
            results = await asyncio.gather(
                *(_run_gemini_voice(idx, v, tmp_dir, sem) for idx, v in enumerate(voices))
            )
            fallback_voices = [v for v in results if v is not None]
        else:
            fallback_voices = list(voices)

        if fallback_voices:
            await asyncio.gather(*(_run_edge_voice(v_cfg, tmp_dir) for v_cfg in fallback_voices))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate Aakh audio briefings (Gemini TTS + Edge fallback)")
    parser.add_argument("--tts-engine", choices=["auto", "gemini", "edge"], default="auto")
    parser.add_argument("--dry-run", action="store_true", help="Build script and inspect config without API calls")
    parser.add_argument("--rpm-delay", type=float, default=None, help="Seconds between Gemini TTS requests")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not DATA_PATH.exists():
        print("  x docs/data/data.json not found — skipping audio")
        return

    with open(CONFIG_PATH, encoding="utf-8") as f:
        config = yaml.safe_load(f)

    audio_cfg = config.get("audio", {})
    voices = audio_cfg.get("voices", [])
    gemini_model = audio_cfg.get("gemini_model", DEFAULT_GEMINI_MODEL)
    rpm_delay = args.rpm_delay if args.rpm_delay is not None else float(audio_cfg.get("rpm_delay_seconds", 2.5))
    ffmpeg_bin = find_ffmpeg()

    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    script = build_script(data)
    word_count = len(script.split())

    print(f"  -> script: {word_count} words (~{word_count // 130 + 1} min)")
    print(f"  -> engine: {args.tts_engine} | ffmpeg: {'yes' if ffmpeg_bin else 'no'}")

    if args.dry_run:
        keys = load_gemini_keys()
        print(f"  -> dry-run: {len(voices)} voices configured, {len(keys)} Gemini key(s) detected.")
        return

    asyncio.run(generate_all(script, voices, args.tts_engine, gemini_model, rpm_delay, ffmpeg_bin))

    for v in voices:
        path = AUDIO_DIR / v["file"]
        if path.exists():
            print(f"  ready {v['file']} ({path.stat().st_size // 1024} KB)")
        else:
            print(f"  x {v['file']} — generation failed")

    print(f"Done: audio files -> {AUDIO_DIR}/")


if __name__ == "__main__":
    main()
