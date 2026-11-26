# AGENT.md — Antigravity IDE Execution & Refinement Playbook

You are operating inside the **Heritage Short** repository (`Before the Plane Lands` / `የህልም ጉዞ`), built for the **B2W0: AI-Content Generation — The Heritage Short** challenge (due **Thursday, 26 November 2026 at 23:59 EAT**).

Everything in this repository is pre-scaffolded and wired around a single JSON contract (`storyboard.json`). Your job is to refine, execute, test, log evidence, and prepare both final deliverables without breaking reproducibility.

---

## 1. WHERE TO ADD API KEYS (`.env`)
Copy `.env.example` to `.env` in the repository root (`cp .env.example .env`). Never commit `.env`.

| Variable | Where to Get It | Required? | Stage(s) Used | Cost / Tier Notes (Verified 2026-11-25) |
|---|---|---|---|---|
| `GEMINI_API_KEY` | Google AI Studio (`aistudio.google.com`) | **Required** | `02_narration.py` (`gemini-3.8-flash-tts`), script refinement (`gemini-3.8-flash`) | Free tier, Ethiopia supported, no card needed |
| `CLOUDFLARE_ACCOUNT_ID` | Cloudflare Dashboard -> Workers & Pages | **Required** | `03_keyframes.py` (`@cf/black-forest-labs/flux-2-klein-4b`) | Free tier: 10,000 neurons/day (~75 images w/ 4 refs) |
| `CLOUDFLARE_API_TOKEN` | Cloudflare Dashboard -> My Profile -> API Tokens (Workers AI Read/Run) | **Required** | `03_keyframes.py` | Free tier, Apache 2.0 weights |
| `WAVESPEED_API_KEY` | WaveSpeed (`wavespeed.ai`) | Optional (recommended) | `04_shots.py` (`wan-2.2-i2v-480p-ultra-fast` / `720p`) & `05_music.py` (`ace-step-1.5`) | $1 free credit on sign-up ($0.05/5s 480p, $0.10/5s 720p; music ~$0.027/90s). If omitted, pipeline automatically uses deterministic FFmpeg Ken Burns (`zoompan`) & procedural warm ambient underscore! |
| `OPENROUTER_API_KEY` | OpenRouter (`openrouter.ai`) | Optional backup | `04_shots.py` (`x-ai/grok-imagine-video-1.5-lite`) | Accepts USDC crypto; $0.02/s (480p) or $0.03/s (720p) |
| `BFL_API_KEY` | Black Forest Labs (`bfl.ai`) | Optional backup | `03_keyframes.py` (`flux-2-klein-4b`) | ~$0.015/image if Cloudflare daily neurons run out |

---

## 2. EXACT COMMANDS TO RUN
- **Validate schema & check environment:**
  `python run.py --validate`
- **Smoke test providers (1 cheap call per configured API, logs to `runs.jsonl`):**
  `make smoke` (or `python run.py --smoke`)
- **Phase 1 Checkpoint — Build Radio Cut (Amharic narration + English subtitles on black screen):**
  `make radio` (or `python run.py --mode radio`)
  -> Outputs `outputs/radio_cut.mp4`. Play to >=3 people from target audience and log feedback in `DESIGN.md`.
- **Phase 2 & 3 — Full End-to-End Film Pipeline (16:9 + 9:16 exports):**
  `make film` (or `python run.py --mode final`)
  -> Outputs `outputs/final_16x9.mp4` and `outputs/final_9x16.mp4`.
- **Single-Shot Live Regeneration (Required for Walkthrough Video!):**
  Edit one line (e.g., `narration_am` or `image_prompt`) in `storyboard.json`, then run:
  `make film`
  Because `pipeline/utils.py` hashes each shot's inputs (`outputs/.cache/`), **only that single modified shot** will make a new API call and log to `runs.jsonl`, while the other 9 shots hit cache (`cache_hit: true`).

---

## 3. WHAT REMAINS TO REFINE & COMPLETE BEFORE SUBMISSION
1. **Amharic Script & Cultural Polish (`storyboard.json`):**
   - Review every `narration_am` line with a native Amharic ear (or run `make radio` and listen carefully). Gemini 3.8 Flash TTS reads Amharic natively, but place names (`ማልዲቭስ`, `ኢንዶኔዢያ`, `አዲስ አበባ`) and poetic pauses (`...` or commas) may need slight spelling/punctuation tweaks for natural warmth.
   - Keep `subtitle_en` <= 40 characters per line (max 2 lines) so it fits cleanly inside the 9:16 safe area.
2. **Character Consistency Tuning (`pipeline/03_keyframes.py` & `storyboard.json`):**
   - Step 1 generates `outputs/refs/ref_sheet.png` (golden character & style reference) and resizes it to `<= 512x512` (`outputs/refs/ref_512.png`), which is Cloudflare `flux-2-klein-4b`'s strict input reference dimension limit.
   - Inspect `outputs/refs/ref_sheet.png` and `outputs/keyframes/s01.png .. s10.png`. If the mother's facial features or clothing drift, refine `character_anchor` in `storyboard.json` and re-run `python run.py --stage keyframes`.
   - Always keep subjects **center-composed** so `06_assemble.py` produces clean center-crops for `9:16` without cutting off faces.
3. **Draft Low, Finish High (`storyboard.json` -> `video_resolution`):**
   - Set `"video_resolution": "480p"` while testing motion prompts (`$0.05`/clip on WaveSpeed), then switch hero shots (`s02`, `s03`, `s05`, `s07`, `s10`) to `"720p"` (`$0.10`/clip) and use `"motion_mode": "ken_burns"` on establishing/static shots (`s01`, `s04`, `s06`, `s08`, `s09`) to stay inside the $1 free sign-up credit!
4. **Complete Required Human Evidence Logs (Graded Heavily in Assignment 1):**
   - `DESIGN.md`: Fill in actual feedback from **User Test #1 (Radio Cut, >=3 people)** and **User Test #2 (Near-Final Cut, >=3 people)** + list exact changes made to `storyboard.json`.
   - `EXPERIMENTS.md`: Log at least **10** `Hypothesis -> Change -> Result` entries backed by `runs.jsonl` seeds/latencies.
   - `FAILURES.md`: Document every real failure hit during execution (rate limits, 512x512 ref cap, Amharic pronunciation, I2V morphing) and how you solved it.
   - `COSTS.md`: Update with your final measured totals from `runs.jsonl`.
   - `ETHICS.md`: Verify consent status before generating any real person's likeness/voice (currently configured for archetypal/non-identifiable characters so it passes the zero-consent-violation gate safely).
5. **Deliverables Checklist (Due 23:59 EAT):**
   - **Assignment 1:** Public GitHub repo URL + written Report (PDF/DOCX/link) covering audience learning, hardest problem, suggested practice that helped vs. didn't, and ceiling work.
   - **Assignment 2:** Vertical `outputs/final_9x16.mp4` (main link) + Horizontal `outputs/final_16x9.mp4` + Walkthrough video (<=5 min showing architecture, one hard trade-off, and live single-shot regeneration in `storyboard.json` + `runs.jsonl`) + Public post with AI label switched on.

---

## 4. ANTI-PATTERNS TO AVOID
- **Do NOT** use `gemini-3.8-flash-lite` for text generation (it only exists as a TTS model; use `gemini-3.8-flash` or `gemini-3.5-flash-lite`).
- **Do NOT** run Wan 2.2 TI2V-5B locally on a 16 GB T4 (requires ~24 GB VRAM; use hosted APIs or Ken Burns fallback).
- **Do NOT** put text/titles inside image generation prompts (FLUX garbles text; `06_assemble.py` burns subtitles and renders the AI end card cleanly in FFmpeg).
- **Do NOT** commit `.env` or API keys.
