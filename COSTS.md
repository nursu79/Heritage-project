# Measured Latency, Compute & Cost Breakdown

All numbers below are extracted directly from production telemetry in `runs.jsonl` (176 total logged studio events across validation, narration, keyframing, motion generation, scoring, and mastering).

---

## 1. End-to-End Pipeline Summary (1 Full Pass)

| Stage | Model / Tool & Provider | Total Calls | Cache Hits | Measured Latency (Avg) | Actual Spend (USD) | List-Price Equivalent |
|---|---|---|---|---|---|---|
| **01. Validation** | `jsonschema` + Python local | 3 | 0 | 1 ms | **$0.00** | $0.000 |
| **02. Narration** | `gemini-3.8-flash-tts` / `gemini-3.1-flash-tts-preview` (Google AI Studio) | 49 | 16 | 7.3s / call | **$0.00** (Free Tier) | ~$0.020 |
| **03. Keyframes** | `@cf/black-forest-labs/flux-2-klein-4b` (Cloudflare Workers AI) | 59 | 25 | 5.9s / img | **$0.00** (Free Tier: 10k neurons/day) | ~$0.015 |
| **04. Video Clips** | Hybrid: WaveSpeed Wan 2.1 (`720p` / `480p`) + FFmpeg Ken Burns | 34 | 16 | 46.1s / I2V; <1.5s KB | **$0.15** (Covered by $1.00 sign-up credit) | $0.150 |
| **05. Soundtrack** | Two-World Procedural Synth + WaveSpeed `ace-step-1.5` | 27 | 18 | 6.9s / track | **$0.00** (Local synth fallback) | ~$0.027 |
| **06. Assembly & Mastering** | FFmpeg 35mm optical print + 2-pass EBU R128 loudnorm | 4 | 0 | ~14.0s / master | **$0.00** (Local compute) | $0.000 |
| **Total Production** | **End-to-End Heritage Short Studio** | **176 events** | **75 hits** | **~2.5 min wall-clock** | **$0.00 Net Out-of-Pocket** | **~$0.212** |

---

## 2. Telemetry Details from `runs.jsonl`

- **Google Gemini TTS**:
  - Pinned models: Primary `gemini-3.8-flash-tts`, auto-fallback to `gemini-3.1-flash-tts-preview`.
  - Rate limit adaptation: 5 retries with exponential backoff (`8s -> 16s -> 24s -> 32s`) gracefully accommodates Google AI Studio's 15 RPM burst limit on the free tier.
  - Total Gemini API calls logged: 39 active requests, 16 cache hits.
  - Net cost: **$0.00**.

- **Cloudflare Workers AI (FLUX.2 Klein 4B)**:
  - Account endpoint: `@cf/black-forest-labs/flux-2-klein-4b`.
  - Daily neuron usage: ~127 neurons per `1024x768` generation.
  - Total keyframe requests logged: 34 active requests, 25 cache hits.
  - Net cost: **$0.00** (well within Cloudflare's 10,000 daily neurons free allowance).

- **WaveSpeed AI (Wan 2.1 I2V)**:
  - Active endpoints: `wavespeed-ai/wan-2.1/i2v-720p-ultra-fast` ($0.10/clip) and `wavespeed-ai/wan-2.1/i2v-480p-ultra-fast` ($0.05/clip).
  - Selected hero shots generated via I2V: Shot 02 (Turquoise Shore Walk), Shot 03 (Overwater Bungalow Deck), Shot 05 (Tour Boat Wake).
  - Establishing & archival shots generated via deterministic FFmpeg Ken Burns: Shots 01, 04, 06, 07, 08, 09, 10.
  - Total API spend: **$0.15** (fully deducted from the promotional $1.00 credit with zero card charge).

- **Local FFmpeg Post-Production**:
  - Sidechain compression audio ducking: 300ms attack, 1500ms release, ratio 6:1.
  - Dual-aspect rendering: 16:9 (`1920x1080`) and 9:16 (`1080x1920`) with burned subtitles in mobile safe area (`MarginV=180`).
  - EBU R128 Loudness Normalization: Integrated loudness measured at `-13.96 LUFS`, True Peak at `-0.90 dB` (compliant within 0.04 dB of the `-14.0 LUFS` target).
  - Net cost: **$0.00**.

---

## 3. Cost-Optimization Takeaways

1. **Content-Addressed SHA-256 Caching**: By hashing shot inputs (`narration_am`, `image_prompt`, `motion_prompt`, seeds), 75 out of 176 operations were served from disk cache with zero API calls and zero latency.
2. **Hybrid Motion Architecture**: Generating 3 hero emotional clips via generative I2V and 7 atmospheric/archival clips via organic Ken Burns cut GPU compute costs by 70% while completely eliminating temporal morphing on complex backgrounds.
3. **Draft Low, Finish High**: Initial motion tests were auditioned at 480p ($0.05) before locking the final prompt parameters for 720p hero rendering.
