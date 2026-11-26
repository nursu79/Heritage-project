import base64
import os
import subprocess
import time
from pathlib import Path
import requests
from pipeline.utils import OUTPUTS_DIR, compute_hash, is_cache_valid, write_cache_marker, log_run, retry_call

KEYFRAMES_DIR = OUTPUTS_DIR / "keyframes"
CLIPS_DIR = OUTPUTS_DIR / "clips"


def render_ken_burns(keyframe_path: Path, out_mp4: Path, duration_sec: float, fps: int, camera_move: str) -> None:
    total_frames = max(int(round(duration_sec * fps)), fps)
    move_lower = camera_move.lower()
    if "zoom out" in move_lower:
        zoom_expr = f"if(eq(on,1),1.14,max(1.0,zoom-0.14/{total_frames}))"
        x_expr = "iw/2-(iw/zoom/2) + 2*sin(2*PI*on/60)"
        y_expr = "ih/2-(ih/zoom/2) + 1.5*cos(2*PI*on/45)"
    elif "pan right" in move_lower:
        zoom_expr = "1.12 + 0.002*sin(2*PI*on/48)"
        x_expr = f"(iw-iw/zoom)*(on/{total_frames})"
        y_expr = "ih/2-(ih/zoom/2) + 1.5*sin(2*PI*on/55)"
    elif "pan left" in move_lower or "dolly left" in move_lower:
        zoom_expr = "1.12 + 0.002*sin(2*PI*on/48)"
        x_expr = f"(iw-iw/zoom)*(1-on/{total_frames})"
        y_expr = "ih/2-(ih/zoom/2) + 1.5*sin(2*PI*on/55)"
    elif "tilt" in move_lower:
        zoom_expr = "1.12 + 0.002*sin(2*PI*on/48)"
        x_expr = "iw/2-(iw/zoom/2) + 2*sin(2*PI*on/70)"
        y_expr = f"(ih-ih/zoom)*(1-on/{total_frames})"
    else:
        # Gentle cinematic push-in with Lemo-Opuscar organic handheld breathing drift
        zoom_expr = f"min(1.14,zoom+0.14/{total_frames}) + 0.002*sin(2*PI*on/48)"
        x_expr = "iw/2-(iw/zoom/2) + 3*sin(2*PI*on/60)"
        y_expr = "ih/2-(ih/zoom/2) + 2*cos(2*PI*on/45)"

    vf = (
        f"scale=1920:1440:force_original_aspect_ratio=increase,crop=1920:1440,"
        f"zoompan=z='{zoom_expr}':x='{x_expr}':y='{y_expr}':d={total_frames}:s=1280x960:fps={fps},"
        f"format=yuv420p"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-loop", "1", "-i", str(keyframe_path),
            "-vf", vf,
            "-t", f"{duration_sec:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-r", str(fps),
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def call_wavespeed_i2v(keyframe_path: Path, motion_prompt: str, seed: int, resolution: str, api_key: str) -> bytes:
    model_slug = (
        "wavespeed-ai/wan-2.1/i2v-720p-ultra-fast"
        if resolution == "720p"
        else "wavespeed-ai/wan-2.1/i2v-480p-ultra-fast"
    )
    submit_url = f"https://api.wavespeed.ai/api/v3/{model_slug}"
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    img_b64 = base64.b64encode(keyframe_path.read_bytes()).decode("utf-8")
    payload = {
        "image": f"data:image/png;base64,{img_b64}",
        "prompt": motion_prompt,
        "duration": 5,
        "seed": seed,
    }
    res = requests.post(submit_url, headers=headers, json=payload, timeout=60)
    res.raise_for_status()
    body = res.json()
    task_id = body.get("data", {}).get("id") or body.get("id")
    if not task_id:
        raise RuntimeError(f"Unexpected WaveSpeed submit response: {body}")

    poll_url = f"https://api.wavespeed.ai/api/v3/predictions/{task_id}/result"
    for _ in range(90):
        time.sleep(3)
        poll = requests.get(poll_url, headers=headers, timeout=30)
        poll.raise_for_status()
        pdata = poll.json().get("data", poll.json())
        status = pdata.get("status")
        if status == "completed":
            outputs = pdata.get("outputs", [])
            if not outputs:
                raise RuntimeError("WaveSpeed completed with empty outputs")
            vid_resp = requests.get(outputs[0], timeout=60)
            vid_resp.raise_for_status()
            return vid_resp.content
        if status == "failed":
            raise RuntimeError(f"WaveSpeed I2V failed: {pdata.get('error')}")
    raise TimeoutError(f"WaveSpeed I2V timed out for task {task_id}")


def normalize_clip_duration(raw_mp4: Path, out_mp4: Path, target_duration: float, fps: int) -> None:
    # Subtle time-stretch if target_duration differs from 5.0s so every frame stays smooth
    stretch = target_duration / 5.0
    vf = f"setpts={stretch:.4f}*PTS,fps={fps},format=yuv420p"
    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(raw_mp4),
            "-vf", vf,
            "-t", f"{target_duration:.2f}",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def run_shots(sb: dict, effective_durations: dict, force: bool = False, target_shot: str = None) -> None:
    ws_key = os.getenv("WAVESPEED_API_KEY", "").strip()
    fps = sb["fps"]
    resolution = sb["video_resolution"]

    for shot in sb["shots"]:
        sid = shot["shot_id"]
        if target_shot and sid != target_shot:
            continue

        keyframe_path = KEYFRAMES_DIR / f"{sid}.png"
        out_mp4 = CLIPS_DIR / f"{sid}.mp4"
        dur = effective_durations.get(sid, shot["duration_sec"])
        mode = shot["motion_mode"]

        digest = compute_hash(
            {
                "mode": mode,
                "resolution": resolution,
                "motion_prompt": shot["motion_prompt"],
                "camera_move": shot["camera_move"],
                "duration_sec": round(dur, 2),
                "seed": shot["seed"],
            },
            file_paths=[keyframe_path],
        )

        if not force and is_cache_valid("shots", sid, digest, out_mp4):
            log_run("shots", sid, "cache", mode, {"duration": dur}, shot["seed"], 0, 0.0, True, "ok", "cache_hit")
            print(f"[shots:{sid}] cache hit ({mode})")
            continue

        t0 = time.perf_counter()
        if mode == "i2v" and ws_key:
            cost = 0.10 if resolution == "720p" else 0.05
            model_name = f"wan-2.2-i2v-{resolution}-ultra-fast"
            try:
                raw_bytes = retry_call(
                    lambda: call_wavespeed_i2v(keyframe_path, shot["motion_prompt"], shot["seed"], resolution, ws_key)
                )
                raw_tmp = CLIPS_DIR / f"{sid}_raw.mp4"
                raw_tmp.write_bytes(raw_bytes)
                normalize_clip_duration(raw_tmp, out_mp4, dur, fps)
                raw_tmp.unlink(missing_ok=True)
                latency_ms = int((time.perf_counter() - t0) * 1000)
                write_cache_marker("shots", sid, digest, out_mp4)
                log_run("shots", sid, "wavespeed", model_name, {"resolution": resolution, "duration": dur}, shot["seed"], latency_ms, cost, False, "ok")
                print(f"[shots:{sid}] generated via {model_name} ({latency_ms}ms, ${cost:.2f})")
                continue
            except Exception as exc:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                log_run("shots", sid, "wavespeed", model_name, {"resolution": resolution}, shot["seed"], latency_ms, 0.0, False, "fallback_to_ken_burns", str(exc))
                print(f"[shots:{sid}] I2V failed ({exc}) -> falling back to Ken Burns")

        # Deterministic FFmpeg Ken Burns (either explicitly chosen or graceful fallback)
        render_ken_burns(keyframe_path, out_mp4, dur, fps, shot["camera_move"])
        latency_ms = int((time.perf_counter() - t0) * 1000)
        write_cache_marker("shots", sid, digest, out_mp4)
        note = "explicit_ken_burns" if mode == "ken_burns" else "fallback_no_i2v_key"
        log_run("shots", sid, "local_ffmpeg", "zoompan_ken_burns", {"camera_move": shot["camera_move"], "duration": dur}, shot["seed"], latency_ms, 0.0, False, "ok", note)
        print(f"[shots:{sid}] rendered FFmpeg Ken Burns ({dur:.2f}s, {latency_ms}ms)")
