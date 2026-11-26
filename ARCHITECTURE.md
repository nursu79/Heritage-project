# Architecture — Contract, Caching & Failure Handling

## 1. Pipeline Topology & Data Contract
```
storyboard.json ──► [01_validate] (JSON Schema gate)
                        │
         ┌──────────────┼──────────────┐
         ▼              ▼              ▼
  [02_narration]  [03_keyframes]   [05_music]
  Gemini 3.8 TTS  FLUX.2 klein     ACE-Step 1.5
  (Amharic WAVs)  (Ref + 10 PNGs)  (3 candidates)
         │              │              │
         │              ▼              │
         │         [04_shots]          │
         │      Wan 2.2 I2V / KB       │
         │              │              │
         └──────────────┼──────────────┘
                        ▼
                 [06_assemble] (FFmpeg)
        sidechaincompress + loudnorm (-14 LUFS)
           + SRT burn-in + 3s AI end card
                        │
          ┌─────────────┴─────────────┐
          ▼                           ▼
 outputs/final_16x9.mp4      outputs/final_9x16.mp4
```

## 2. Content-Addressed Caching (`pipeline/utils.py`)
Each stage computes a 16-char SHA-256 digest over the canonical JSON of its relevant `storyboard.json` parameters plus the raw bytes of any upstream input file (e.g., `ref_512.png` for keyframes, `<shot_id>.png` for video shots). If `outputs/.cache/<stage>_<id>.json` matches the digest and the output file exists, the stage logs `cache_hit: true` (`latency_ms: 0`, `estimated_cost_usd: 0.0`) and skips the API call.

## 3. Dual-Aspect Framing & Audio Mastering
- **Center-Safe Framing:** Keyframes are generated at `1024x768` (`4:3`) with subjects centered via `style_block`. During assembly, FFmpeg scales and center-crops to both `1920x1080` (`16:9`) and `1080x1920` (`9:16`) without clipping faces, while placing burned-in English subtitles at `MarginV=180` in `9:16` to clear mobile UI overlays.
- **Audio Mastering:** `06_assemble.py` delays each shot's Amharic WAV to its exact timeline offset, applies `sidechaincompress` (`threshold=0.02`, `ratio=6`, `attack=300ms`, `release=1500ms`) to duck the instrumental score beneath the voice, and runs two-pass EBU R128 `loudnorm` to `-14 LUFS` (`TP=-1.0 dB`).

## 4. Resilience & Fallbacks
- All external HTTP calls wrap `retry_call()` with exponential backoff (`2s -> 4s -> 8s`).
- If an I2V call fails or quota runs out, `04_shots.py` automatically falls back to deterministic FFmpeg `zoompan` Ken Burns motion (`fallback_to_ken_burns`) and logs the transition in `runs.jsonl`.
