import math
import os
import struct
import time
import wave
from pathlib import Path
import numpy as np
import requests
from pipeline.utils import OUTPUTS_DIR, compute_hash, is_cache_valid, write_cache_marker, log_run, retry_call

MUSIC_DIR = OUTPUTS_DIR / "music"


def synthesize_procedural_underscore(out_wav: Path, duration_sec: float, seed: int, twist_time: float = 51.5) -> None:
    """
    Two-world dynamic soundtrack:
    1. The Dream (t < twist_time): Calm ocean waves, ocean breeze, subtle seagulls, soft warm acoustic pad.
    2. The Twist / Reality (t >= twist_time): Shifts to quiet nocturnal Addis Ababa city ambiance,
       subtle mechanical typing clicks, steaming coffee hiss, and reflective warm acoustic tones.
    """
    sample_rate = 44100
    total_samples = int(duration_sec * sample_rate)
    t = np.linspace(0, duration_sec, total_samples, endpoint=False, dtype=np.float32)

    # 1. Base harmonic bed (soft acoustic krar / felt pad)
    val = np.zeros(total_samples, dtype=np.float32)
    freqs_dream = [174.61, 220.00, 261.63, 329.63]  # Fmaj7
    freqs_reality = [146.83, 220.00, 261.63, 349.23]  # Dm7 reflective

    # Crossfade envelope between dream and reality
    # dream_gain is 1.0 before twist_time, smoothly crossfading to 0.0 over 1.2s
    dream_gain = 0.5 * (1.0 - np.tanh((t - twist_time) / 0.6))
    reality_gain = 1.0 - dream_gain

    # Harmonic tones
    for idx, f in enumerate(freqs_dream):
        val += np.sin(2.0 * np.pi * f * t + idx * 0.4) * (0.09 / (idx + 1)) * dream_gain
    for idx, f in enumerate(freqs_reality):
        val += np.sin(2.0 * np.pi * f * t + idx * 0.3) * (0.08 / (idx + 1)) * reality_gain

    # 2. Dream world: Ocean waves (swell every 8.5s) & ocean breeze
    wave_lfo = np.maximum(0.0, np.sin(2.0 * np.pi * 0.118 * t)) ** 2.5
    np.random.seed(seed)
    white_noise = np.random.normal(0, 0.05, total_samples).astype(np.float32)
    ocean_waves = white_noise * wave_lfo * 0.16 * dream_gain

    # Occasional distant seagull calls (subtle chirps at t=12, 28, 42s)
    seagulls = np.zeros(total_samples, dtype=np.float32)
    for g_time in [12.0, 28.5, 43.0]:
        mask = (t >= g_time) & (t < g_time + 0.8)
        dt = t[mask] - g_time
        freq_sweep = 2900.0 - 700.0 * dt
        chirp = np.sin(2.0 * np.pi * freq_sweep * dt) * np.sin(np.pi * dt / 0.8) * 0.04
        seagulls[mask] += chirp * dream_gain[mask]

    # 3. Reality world: Nocturnal Addis Ababa city ambiance, keyboard typing, coffee steam
    city_drone = np.sin(2.0 * np.pi * 55.0 * t) * 0.03 * reality_gain  # 55Hz room/night hum
    city_noise = white_noise * 0.02 * reality_gain

    # Subtle mechanical keyboard typing clicks (scattered rhythmic taps)
    keyboard_clicks = np.zeros(total_samples, dtype=np.float32)
    if duration_sec > twist_time:
        click_times = np.arange(twist_time + 1.0, duration_sec - 1.0, 0.45)
        click_jitter = np.random.uniform(-0.15, 0.15, len(click_times))
        for ct in click_times + click_jitter:
            if ct + 0.04 < duration_sec:
                idx_c = int(ct * sample_rate)
                length = int(0.03 * sample_rate)
                keyboard_clicks[idx_c:idx_c + length] += np.random.normal(0, 0.04, length).astype(np.float32)

    # Combine all layers: ducking-friendly, spacious, warm
    master_mix = (val + ocean_waves + seagulls + city_drone + city_noise + keyboard_clicks)
    overall_env = np.minimum(1.0, t / 2.5) * np.minimum(1.0, (duration_sec - t) / 3.0)
    samples = np.clip(master_mix * overall_env, -1.0, 1.0) * 32767 * 0.48
    audio_int16 = samples.astype(np.int16)
    stereo = np.column_stack((audio_int16, audio_int16))

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(stereo.tobytes())


def call_wavespeed_acestep(caption: str, bpm: int, duration_sec: float, seed: int, api_key: str) -> bytes:
    url = "https://api.wavespeed.ai/api/v3/wavespeed-ai/ace-step-1.5"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    payload = {
        "prompt": caption,
        "tags": "acoustic, cinematic, instrumental, ambient",
        "lyrics": "[instrumental]",
        "duration": int(duration_sec),
        "bpm": bpm,
        "seed": seed,
    }
    res = requests.post(url, headers=headers, json=payload, timeout=60)
    res.raise_for_status()
    body = res.json()
    task_id = body.get("data", {}).get("id") or body.get("id")
    if not task_id:
        raise RuntimeError(f"Unexpected ACE-Step response: {body}")

    poll_url = f"https://api.wavespeed.ai/api/v3/predictions/{task_id}/result"
    for _ in range(60):
        time.sleep(2)
        poll = requests.get(poll_url, headers=headers, timeout=30)
        poll.raise_for_status()
        pdata = poll.json().get("data", poll.json())
        status = pdata.get("status")
        if status == "completed":
            outputs = pdata.get("outputs", [])
            audio_resp = requests.get(outputs[0], timeout=60)
            audio_resp.raise_for_status()
            return audio_resp.content
        if status == "failed":
            raise RuntimeError(f"ACE-Step failed: {pdata.get('error')}")
    raise TimeoutError("ACE-Step timed out")


def run_music(sb: dict, total_film_sec: float, force: bool = False) -> Path:
    cue = sb["music_cue"]
    ws_key = os.getenv("WAVESPEED_API_KEY", "").strip()
    dur = max(total_film_sec + 4.0, cue["duration_sec"])
    selected_idx = cue["selected_candidate"]

    # Generate up to 3 candidates (or the selected candidate) for auditioning
    for idx in range(1, 4):
        cand_seed = cue["seed"] + (idx - 1)
        out_wav = MUSIC_DIR / f"candidate_{idx}.wav"
        digest = compute_hash({
            "model": "ace-step-1.5",
            "caption": cue["caption"],
            "bpm": cue["bpm"],
            "key": cue["musical_key"],
            "duration": round(dur, 1),
            "seed": cand_seed,
        })

        if not force and is_cache_valid("music", f"cand_{idx}", digest, out_wav):
            log_run("music", f"cand_{idx}", "cache", "ace-step-1.5", {"bpm": cue["bpm"]}, cand_seed, 0, 0.0, True, "ok", "cache_hit")
            continue

        t0 = time.perf_counter()
        if ws_key:
            cost = round(dur * 0.0003, 5)
            try:
                raw_audio = retry_call(lambda: call_wavespeed_acestep(cue["caption"], cue["bpm"], dur, cand_seed, ws_key))
                out_wav.write_bytes(raw_audio)
                latency_ms = int((time.perf_counter() - t0) * 1000)
                write_cache_marker("music", f"cand_{idx}", digest, out_wav)
                log_run("music", f"cand_{idx}", "wavespeed", "ace-step-1.5", {"bpm": cue["bpm"], "duration": dur}, cand_seed, latency_ms, cost, False, "ok")
                print(f"[music:cand_{idx}] generated via ACE-Step 1.5 ({latency_ms}ms, ${cost:.4f})")
                continue
            except Exception as exc:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                log_run("music", f"cand_{idx}", "wavespeed", "ace-step-1.5", {}, cand_seed, latency_ms, 0.0, False, "fallback_local", str(exc))

        twist_time = sum(s["duration_sec"] for s in sb.get("shots", [])[:7]) or 51.5
        synthesize_procedural_underscore(out_wav, dur, cand_seed, twist_time=twist_time)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        write_cache_marker("music", f"cand_{idx}", digest, out_wav)
        log_run("music", f"cand_{idx}", "local_synth", "fmaj7_warm_pad", {"bpm": cue["bpm"], "duration": dur}, cand_seed, latency_ms, 0.0, False, "ok", "procedural_underscore")
        print(f"[music:cand_{idx}] synthesized warm underscore ({dur:.1f}s)")

    chosen = MUSIC_DIR / f"candidate_{selected_idx}.wav"
    print(f"[music] selected candidate_{selected_idx}.wav")
    return chosen
