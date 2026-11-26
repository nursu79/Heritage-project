import base64
import io
import os
import time
from pathlib import Path
from PIL import Image, ImageDraw
import requests
from pipeline.utils import OUTPUTS_DIR, compute_hash, is_cache_valid, write_cache_marker, log_run, retry_call

REFS_DIR = OUTPUTS_DIR / "refs"
KEYFRAMES_DIR = OUTPUTS_DIR / "keyframes"
CF_MODEL = "@cf/black-forest-labs/flux-2-klein-4b"


def call_cloudflare_flux(
    prompt: str,
    seed: int,
    width: int,
    height: int,
    ref_images: list,
    account_id: str,
    api_token: str,
) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/{CF_MODEL}"
    headers = {"Authorization": f"Bearer {api_token}"}

    # Cloudflare flux-2-klein-4b strictly requires multipart/form-data payload
    files_payload = {}
    if ref_images:
        for idx, ref_path in enumerate(ref_images[:4]):
            files_payload[f"input_image_{idx}"] = (
                Path(ref_path).name,
                Path(ref_path).read_bytes(),
                "image/png",
            )

    data_payload = {
        "prompt": prompt,
        "seed": str(seed),
        "width": str(width),
        "height": str(height),
        "num_steps": "4",
    }
    resp = requests.post(url, headers=headers, data=data_payload, files=files_payload, timeout=90)

    if not resp.ok:
        try:
            err_json = resp.json()
            err_msg = err_json.get("errors", [{}])[0].get("message", resp.text)
        except Exception:
            err_msg = resp.text
        raise RuntimeError(f"Cloudflare FLUX API {resp.status_code}: {err_msg}")
    ctype = resp.headers.get("Content-Type", "")
    if "application/json" in ctype:
        body = resp.json()
        if not body.get("success", True):
            raise RuntimeError(f"Cloudflare Workers AI error: {body}")
        img_b64 = body["result"]["image"]
        return base64.b64decode(img_b64)
    return resp.content


def make_placeholder_frame(out_path: Path, label: str, width: int = 1024, height: int = 768) -> None:
    img = Image.new("RGB", (width, height), color=(36, 44, 54))
    draw = ImageDraw.Draw(img)
    draw.rectangle([40, 40, width - 40, height - 40], outline=(212, 175, 55), width=4)
    draw.text((80, height // 2 - 20), f"KEYFRAME PLACEHOLDER: {label}", fill=(245, 240, 230))
    img.save(out_path, format="PNG")


def ensure_reference_sheet(sb: dict, force: bool = False) -> Path:
    ref_full = REFS_DIR / "ref_sheet.png"
    ref_512 = REFS_DIR / "ref_512.png"
    prompt = (
        f"Character reference sheet, front portrait and three-quarter warm smile portrait side by side: "
        f"{sb['character_anchor']}. {sb['style_block']}"
    )
    digest = compute_hash({"model": CF_MODEL, "prompt": prompt, "seed": 777})

    if not force and is_cache_valid("refs", "golden", digest, ref_512):
        log_run("keyframes", "ref_sheet", "cloudflare", CF_MODEL, {"step": "reference"}, 777, 0, 0.0, True, "ok", "cache_hit")
        return ref_512

    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()
    t0 = time.perf_counter()

    if account_id and api_token:
        raw = retry_call(lambda: call_cloudflare_flux(prompt, 777, 1024, 768, [], account_id, api_token))
        ref_full.write_bytes(raw)
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        # Cloudflare flux-2-klein-4b requires each reference image <= 512x512
        img.thumbnail((512, 512), Image.Resampling.LANCZOS)
        img.save(ref_512, format="PNG")
        latency_ms = int((time.perf_counter() - t0) * 1000)
        write_cache_marker("refs", "golden", digest, ref_512)
        log_run("keyframes", "ref_sheet", "cloudflare", CF_MODEL, {"size": "1024x768->512"}, 777, latency_ms, 0.0, False, "ok")
        print(f"[keyframes:ref_sheet] generated & resized <=512x512 ({latency_ms}ms)")
    else:
        make_placeholder_frame(ref_full, "GOLDEN CHARACTER REFERENCE")
        make_placeholder_frame(ref_512, "GOLDEN REF 512", 512, 384)
        latency_ms = int((time.perf_counter() - t0) * 1000)
        log_run("keyframes", "ref_sheet", "local_pillow", "placeholder", {}, 777, latency_ms, 0.0, False, "fallback_no_key")
        print("[keyframes:ref_sheet] CLOUDFLARE keys missing -> wrote placeholder ref")

    return ref_512


def run_keyframes(sb: dict, force: bool = False, target_shot: str = None) -> None:
    ref_512 = ensure_reference_sheet(sb, force=force)
    account_id = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()
    api_token = os.getenv("CLOUDFLARE_API_TOKEN", "").strip()

    for shot in sb["shots"]:
        sid = shot["shot_id"]
        if target_shot and sid != target_shot:
            continue

        out_png = KEYFRAMES_DIR / f"{sid}.png"
        full_prompt = (
            f"{shot['shot_size']}. {shot['image_prompt']}. "
            f"Character consistency: {sb['character_anchor']}. "
            f"Style: {sb['style_block']}"
        )
        digest = compute_hash(
            {"model": CF_MODEL, "prompt": full_prompt, "seed": shot["seed"]},
            file_paths=[ref_512],
        )

        if not force and is_cache_valid("keyframes", sid, digest, out_png):
            log_run("keyframes", sid, "cloudflare", CF_MODEL, {"seed": shot["seed"]}, shot["seed"], 0, 0.0, True, "ok", "cache_hit")
            print(f"[keyframes:{sid}] cache hit")
            continue

        t0 = time.perf_counter()
        if account_id and api_token:
            try:
                raw = retry_call(
                    lambda: call_cloudflare_flux(full_prompt, shot["seed"], 1024, 768, [ref_512], account_id, api_token)
                )
                out_png.write_bytes(raw)
                latency_ms = int((time.perf_counter() - t0) * 1000)
                write_cache_marker("keyframes", sid, digest, out_png)
                log_run(
                    "keyframes", sid, "cloudflare", CF_MODEL,
                    {"width": 1024, "height": 768, "refs": 1},
                    shot["seed"], latency_ms, 0.0, False, "ok"
                )
                print(f"[keyframes:{sid}] generated via {CF_MODEL} ({latency_ms}ms)")
            except Exception as exc:
                latency_ms = int((time.perf_counter() - t0) * 1000)
                log_run("keyframes", sid, "cloudflare", CF_MODEL, {}, shot["seed"], latency_ms, 0.0, False, "error", str(exc))
                raise
        else:
            make_placeholder_frame(out_png, f"{sid} — {shot['shot_size']}")
            latency_ms = int((time.perf_counter() - t0) * 1000)
            log_run("keyframes", sid, "local_pillow", "placeholder", {}, shot["seed"], latency_ms, 0.0, False, "fallback_no_key")
            print(f"[keyframes:{sid}] CLOUDFLARE keys missing -> wrote placeholder frame")
