import json
from pathlib import Path
from jsonschema import validate, ValidationError

ROOT_DIR = Path(__file__).resolve().parent.parent
STORYBOARD_PATH = ROOT_DIR / "storyboard.json"
SCHEMA_PATH = ROOT_DIR / "schema" / "storyboard.schema.json"


def validate_storyboard() -> dict:
    sb = json.loads(STORYBOARD_PATH.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        validate(instance=sb, schema=schema)
    except ValidationError as e:
        raise ValueError(f"Storyboard schema validation failed at {list(e.path)}: {e.message}") from e

    shot_ids = [s["shot_id"] for s in sb["shots"]]
    if len(shot_ids) != len(set(shot_ids)):
        raise ValueError("Duplicate shot_id values detected in storyboard.json")

    total_dur = sum(s["duration_sec"] for s in sb["shots"])
    if not (55.0 <= total_dur <= 95.0):
        print(f"[warn] Total planned duration is {total_dur:.1f}s (target film window is 60-90s)")

    print(f"[validate] OK — {len(sb['shots'])} shots, planned duration {total_dur:.1f}s")
    return sb


if __name__ == "__main__":
    validate_storyboard()
