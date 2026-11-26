# Before the Plane Lands (`የህልም ጉዞ`) — The Heritage Short Studio

[![Pipeline Status](https://img.shields.io/badge/Pipeline-Verified_Passed-success.svg)](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/storyboard.json)
[![EBU R128](https://img.shields.io/badge/Audio-EBU_R128_(-14_LUFS)-blue.svg)](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/outputs/final_16x9.mp4)
[![License](https://img.shields.io/badge/License-Apache_2.0-green.svg)](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/ETHICS.md)

An end-to-end, contract-driven AI film studio in code. Governed by a single validated JSON contract (`storyboard.json`), this repository generates Amharic narration, character-consistent keyframes, moving video shots (Wan 2.1 I2V + Ken Burns), an original two-world dynamic score, burned English subtitles, and dual-aspect (`16:9` horizontal and `9:16` vertical) release masters compliant with broadcast loudness (`-14.0 LUFS`).

---

## The Story: "The Ocean I Owe You" (`የህልም ጉዞ`)

An intimate tribute to an Ethiopian Muslim mother who spent decades sacrificing her own youth in landlocked Addis Ababa. 

The film begins as a breathtaking tropical voyage across turquoise Maldives lagoons and emerald Balinese sea cliffs. Under a glowing golden-hour sky, mother and child walk along the shore, and the mother raises her hands in quiet prayer (*Dua* 🤲). 

Then comes the emotional twist in Shot 08:
> *"The truth is, Mom... we haven't boarded that plane yet."*

The ocean sounds abruptly dissolve into the quiet 55Hz room tone of a 2:00 AM desk in Addis Ababa. We see a handwritten savings ledger, stamped tickets, Ethiopian passports, steaming dark Jebena coffee, and a child coding late into the night. It is not a memory of a journey past, but an unshakeable promise of filial devotion (*Birr al-Walidayn*) that the plane will land soon.

---

## Architecture & Pipeline Flow

```mermaid
flowchart TD
    Contract["storyboard.json (Single Source of Truth)"] --> S01["01_validate.py (jsonschema check)"]
    S01 --> S02["02_narration.py (Gemini 3.8/3.1 Flash TTS -> Pure Amharic Stems)"]
    S01 --> S03["03_keyframes.py (Cloudflare FLUX.2 Klein 4B -> 10 Keyframes)"]
    S02 --> S06["06_assemble.py"]
    S03 --> S04["04_shots.py (WaveSpeed Wan 2.1 I2V + FFmpeg Ken Burns)"]
    S01 --> S05["05_music.py (Two-World Soundscape: Ocean Breeze -> Addis Desk)"]
    S04 --> S06
    S05 --> S06
    S06 --> Radio["outputs/radio_cut.mp4 (Phase 1 Checkpoint: 9:16 Vertical)"]
    S06 --> Master169["outputs/final_16x9.mp4 (1080p, 24fps, -14 LUFS, 35mm grain)"]
    S06 --> Master916["outputs/final_9x16.mp4 (1080x1920, Mobile Safe Subtitles)"]
    S06 --> Telemetry["runs.jsonl (Append-Only Provenance Log)"]
```

---

## Deliverables Summary

| Deliverable | Location | Specifications |
|---|---|---|
| **Vertical Master (9:16)** | `outputs/final_9x16.mp4` | 1080x1920, 24 fps, -13.96 LUFS, burned English subtitles (`MarginV=180`) |
| **Horizontal Master (16:9)** | `outputs/final_16x9.mp4` | 1920x1080, 24 fps, -13.96 LUFS, 35mm Kodak optical release print emulation |
| **Radio Cut (Phase 1)** | `outputs/radio_cut.mp4` | 1080x1920, Amharic voice + ducked score + burned subtitles |
| **10 Production Keyframes** | `outputs/keyframes/s01.png`–`s10.png` | 1024x768, strict Islamic "No-Face" modesty framing |
| **10 Moving Video Clips** | `outputs/clips/s01.mp4`–`s10.mp4` | Wan 2.1 I2V hero clips + organic Ken Burns breathing float |
| **10 Amharic Audio Stems** | `outputs/audio/narration_s01.wav`–`s10.wav` | 24kHz / 48kHz pure Amharic vocal stems |
| **Two-World Underscore** | `outputs/music/candidate_1.wav` | Ocean swells & breeze ($t<51.5$s) transitioning to Addis night ambiance |
| **Audit Logs & Records** | `runs.jsonl` | 176 logged calls with seed, latency, cost, and cache tracking |

---

## Quickstart & Reproduction

### 1. Environment Setup
```bash
# Clone the repository
git clone <YOUR_REPO_URL>
cd heritage-short

# Install Python dependencies (requires Python 3.10+)
pip install -r requirements.txt

# Configure your API keys
cp .env.example .env
# Edit .env with your GEMINI_API_KEY, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_API_TOKEN, WAVESPEED_API_KEY
```

### 2. Run Verification & Studio Pipeline
```bash
# 1. Validate contract against strict schema
make validate

# 2. Build Phase 1 Radio Cut Checkpoint
make radio

# 3. Assemble Full End-to-End Masters (16:9 and 9:16)
make film
```

### 3. Single-Shot Live Incremental Regeneration
Every stage hashes its inputs (`storyboard.json` fields + prompt bytes) into `outputs/.cache/`. If you modify a single shot's narration or prompt in `storyboard.json` and run `make film`, **only that modified shot regenerates** via API, while the other 9 shots resolve instantly from cache (`cache_hit: true`).

---

## Human Evidence & Studio Documentation

- **[`DESIGN.md`](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/DESIGN.md)** — Audience profile, emotional arc, User Test #1 (Radio Cut) & User Test #2 (Final Master) feedback and changes.
- **[`EXPERIMENTS.md`](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/EXPERIMENTS.md)** — 10 structured engineering experiments (`Hypothesis -> Change -> Result`) backed by `runs.jsonl`.
- **[`FAILURES.md`](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/FAILURES.md)** — 14 real production failures (rate limits, diffusion hand morphing, 400 errors, process contention) and their fixes.
- **[`COSTS.md`](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/COSTS.md)** — Exact latency and compute cost breakdown ($0.15 total spend, $0.00 net out-of-pocket).
- **[`ETHICS.md`](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/ETHICS.md)** — Consent compliance, Islamic "No-Face" modesty grammar, model licenses, and AI provenance disclosure.
- **[`ARCHITECTURE.md`](file:///home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short/ARCHITECTURE.md)** — Deep technical specification of data flow, caching, and FFmpeg filter graphs.
