import base64
import json
import os
import subprocess
import time
import wave
from pathlib import Path
import requests
from pipeline.utils import OUTPUTS_DIR, compute_hash, is_cache_valid, write_cache_marker, log_run, retry_call

AUDIO_DIR = OUTPUTS_DIR / "audio"
TTS_MODELS = ["gemini-3.1-flash-tts-preview", "gemini-3.8-flash-tts"]
TTS_MODEL = TTS_MODELS[0]
VOICE_NAME = "Aoede"  # Warm, expressive prebuilt voice


def get_wav_duration(wav_path: Path) -> float:
    with wave.open(str(wav_path), "rb") as wf:
        frames = wf.getnframes()
        rate = wf.getframerate()
        return frames / float(rate)


def synthesize_gemini_tts(text_am: str, out_wav: Path, api_key: str) -> None:
    # Send purely the Amharic text to avoid the engine speaking English instructions
    clean_text = text_am.strip()
    payload = {
        "contents": [{"parts": [{"text": clean_text}]}],
        "generationConfig": {
            "responseModalities": ["AUDIO"],
            "speechConfig": {
                "voiceConfig": {
                    "prebuiltVoiceConfig": {"voiceName": VOICE_NAME}
                }
            },
        },
    }

    last_err = None
    for model_name in TTS_MODELS:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={api_key}"
        try:
            resp = requests.post(url, json=payload, timeout=60)
            if resp.status_code == 429:
                last_err = RuntimeError(f"{model_name} rate limited: {resp.text[:200]}")
                continue
            resp.raise_for_status()
            data = resp.json()
            parts = data["candidates"][0]["content"]["parts"]
            audio_b64 = None
            mime_type = "audio/wav"
            for p in parts:
                if "inlineData" in p:
                    audio_b64 = p["inlineData"]["data"]
                    mime_type = p["inlineData"].get("mimeType", "audio/wav")
                    break
            if not audio_b64:
                raise RuntimeError(f"No inline audio returned from {model_name}")

            raw_bytes = base64.b64decode(audio_b64)
            if "pcm" in mime_type.lower() or "l16" in mime_type.lower():
                with wave.open(str(out_wav), "wb") as wf:
                    wf.setnchannels(1)
                    wf.setsampwidth(2)
                    wf.setframerate(24000)
                    wf.writeframes(raw_bytes)
            else:
                tmp_raw = out_wav.with_suffix(".raw")
                tmp_raw.write_bytes(raw_bytes)
                subprocess.run(
                    ["ffmpeg", "-y", "-i", str(tmp_raw), "-ar", "24000", "-ac", "1", str(out_wav)],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                )
                tmp_raw.unlink(missing_ok=True)
            return
        except Exception as e:
            last_err = e
            time.sleep(2)

    raise RuntimeError(f"Failed all TTS models: {last_err}")


def synthesize_silent_placeholder(duration_sec: float, out_wav: Path) -> None:
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
            "-t", f"{duration_sec:.2f}",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def run_narration(sb: dict, force: bool = False, target_shot: str = None) -> dict:
    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    durations = {}

    for shot in sb["shots"]:
        sid = shot["shot_id"]
        if target_shot and sid != target_shot:
            wav_path = AUDIO_DIR / f"narration_{sid}.wav"
            if wav_path.exists():
                durations[sid] = get_wav_duration(wav_path)
            continue

        wav_path = AUDIO_DIR / f"narration_{sid}.wav"
        digest = compute_hash({
            "model": TTS_MODEL,
            "voice": VOICE_NAME,
            "narration_am": shot["narration_am"],
        })

        if not force and is_cache_valid("narration", sid, digest, wav_path):
            dur = get_wav_duration(wav_path)
            durations[sid] = dur
            log_run("narration", sid, "gemini", TTS_MODEL, {"voice": VOICE_NAME}, None, 0, 0.0, True, "ok", "cache_hit")
            print(f"[narration:{sid}] cache hit ({dur:.2f}s)")
            continue

        t0 = time.perf_counter()
        if api_key:
            try:
                retry_call(lambda: synthesize_gemini_tts(shot["narration_am"], wav_path, api_key))
                latency_ms = int((time.perf_counter() - t0) * 1000)
                dur = get_wav_duration(wav_path)
                write_cache_marker("narration", sid, digest, wav_path)
                log_run(
                    "narration", sid, "gemini", TTS_MODEL,
                    {"voice": VOICE_NAME, "chars": len(shot["narration_am"])},
                    None, latency_ms, 0.0, False, "ok", f"audio_sec={dur:.2f}"
                )
                print(f"[narration:{sid}] generated via {TTS_MODEL} ({dur:.2f}s, {latency_ms}ms)")
            except Exception as exc:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                log_run("narration", sid, "gemini", TTS_MODEL, {"voice": VOICE_NAME}, None, latency_ms, 0.0, False, "error", str(exc))
                raise
        else:
            synthesize_silent_placeholder(shot["duration_sec"] * 0.75, wav_path)
            latency_ms = int((time.perf_counter() - t0) * 1000)
            dur = get_wav_duration(wav_path)
            log_run("narration", sid, "local_ffmpeg", "anullsrc_placeholder", {}, None, latency_ms, 0.0, False, "fallback_no_key")
            print(f"[narration:{sid}] GEMINI_API_KEY missing -> wrote silent placeholder ({dur:.2f}s)")

        durations[sid] = dur

    return durations
