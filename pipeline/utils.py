import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, Optional

ROOT_DIR = Path(__file__).resolve().parent.parent
OUTPUTS_DIR = ROOT_DIR / "outputs"
CACHE_DIR = OUTPUTS_DIR / ".cache"
RUNS_LOG = ROOT_DIR / "runs.jsonl"


def ensure_dirs() -> None:
    for sub in ["refs", "audio", "keyframes", "clips", "music", ".cache", "temp"]:
        (OUTPUTS_DIR / sub).mkdir(parents=True, exist_ok=True)


def compute_hash(payload: Dict[str, Any], file_paths: Optional[list] = None) -> str:
    h = hashlib.sha256()
    canonical = json.dumps(payload, sort_keys=True, ensure_ascii=False)
    h.update(canonical.encode("utf-8"))
    if file_paths:
        for fp in file_paths:
            p = Path(fp)
            if p.exists():
                h.update(p.read_bytes())
    return h.hexdigest()[:16]


def is_cache_valid(stage: str, item_id: str, digest: str, output_file: Path) -> bool:
    marker = CACHE_DIR / f"{stage}_{item_id}.json"
    if not marker.exists() or not output_file.exists() or output_file.stat().st_size == 0:
        return False
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
        return data.get("digest") == digest
    except Exception:
        return False


def write_cache_marker(stage: str, item_id: str, digest: str, output_file: Path) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    marker = CACHE_DIR / f"{stage}_{item_id}.json"
    marker.write_text(
        json.dumps(
            {
                "stage": stage,
                "item_id": item_id,
                "digest": digest,
                "output": str(output_file.relative_to(ROOT_DIR)),
                "updated_at": datetime.now(timezone.utc).isoformat(),
            },
            indent=2,
        ),
        encoding="utf-8",
    )


def log_run(
    stage: str,
    shot_id: str,
    provider: str,
    model: str,
    params: Dict[str, Any],
    seed: Optional[int],
    latency_ms: int,
    estimated_cost_usd: float,
    cache_hit: bool,
    status: str,
    note: str = "",
) -> None:
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "stage": stage,
        "shot_id": shot_id,
        "provider": provider,
        "model": model,
        "params": params,
        "seed": seed,
        "latency_ms": latency_ms,
        "estimated_cost_usd": round(estimated_cost_usd, 6),
        "cache_hit": cache_hit,
        "status": status,
        "note": note,
    }
    with RUNS_LOG.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def retry_call(fn: Callable[[], Any], retries: int = 5, base_delay: float = 4.0) -> Any:
    last_err = None
    for attempt in range(1, retries + 1):
        try:
            return fn()
        except Exception as exc:
            last_err = exc
            if attempt == retries:
                break
            sleep_sec = base_delay * (2 ** (attempt - 1))
            if "429" in str(exc):
                sleep_sec = max(sleep_sec, 8.0 * attempt)
            print(f"[retry {attempt}/{retries}] {exc} -> sleeping {sleep_sec:.1f}s")
            time.sleep(sleep_sec)
    raise RuntimeError(f"Failed after {retries} retries: {last_err}") from last_err
