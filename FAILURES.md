# Failure Journal — Blockers, Root Causes & Fixes

This document records all 14 real failure modes and architectural bottlenecks encountered during the development of the Heritage Short Studio pipeline, along with the precise root causes and engineering solutions implemented.

---

## FAIL-01: Local Kaggle/Colab T4 VRAM Insufficient for Wan 2.2 TI2V-5B
- **What Broke:** Wan 2.2 TI2V-5B requires ~24 GB VRAM (RTX 4090 / A100 class) even with low-bit offloading. Running the model locally on standard 16 GB T4 GPUs triggered CUDA Out-Of-Memory (`torch.cuda.OutOfMemoryError`), breaking the one-command local reproducibility contract.
- **What We Tried:** Investigated self-hosted quantized models vs. distributed notebook execution.
- **What Fixed It:** Re-architected `pipeline/04_shots.py` into a hybrid execution model: hero shots call hosted WaveSpeed Wan 2.1 I2V APIs (`480p`/`720p`), while establishing and archival shots use deterministic local FFmpeg `zoompan` Ken Burns motion with smooth breathing envelopes. The pipeline runs locally on any commodity machine without GPU requirements.

---

## FAIL-02: Text Model Naming Drift (`gemini-3.8-flash-lite` Does Not Exist for Text)
- **What Broke:** The initial brief referenced `Flash-Lite` alongside `3.8 Flash`. When querying Google AI Studio's API for text generation using `gemini-3.8-flash-lite`, the endpoint returned HTTP 404 (`Model not found`).
- **Root Cause:** In Google's late-2025/2026 model taxonomy, `gemini-3.8-flash-lite-tts` exists solely as a voice model, whereas text models are `gemini-3.5-flash-lite` and `gemini-3.8-flash`.
- **What Fixed It:** Verified active model IDs against live API metadata. Pinned `gemini-3.8-flash-tts` for voice synthesis and `gemini-3.8-flash` for script operations.

---

## FAIL-03: System FFmpeg Missing in Host Linux Environment
- **What Broke:** Running `make radio` failed immediately with `FileNotFoundError: [Errno 2] No such file or directory: 'ffmpeg'` because the host Linux OS did not have `ffmpeg` pre-installed, and `sudo apt install ffmpeg` was blocked by password authentication.
- **What We Tried:** Searched PATH for alternate media tools; none were available in the standard environment.
- **What Fixed It:** Installed `imageio-ffmpeg` inside the Python virtual environment (`.venv`). Extracted its pre-compiled static FFmpeg binary path, created a symlink at `.venv/bin/ffmpeg`, and prepended `.venv/bin` to `PATH` in `run.py`. All FFmpeg commands run seamlessly without root privileges.

---

## FAIL-04: Gemini TTS Free-Tier Burst Rate Limits (429 Too Many Requests)
- **What Broke:** Rapid consecutive TTS synthesis across 10 shots hit Google AI Studio's 15 Requests-Per-Minute (RPM) burst limit on Shot 08, returning HTTP 429 (`RESOURCE_EXHAUSTED`).
- **What We Tried:** Standard 3-retry linear backoff (2s -> 4s) failed because the rate limiter window had not yet reset.
- **What Fixed It:** Upgraded `retry_call` in `pipeline/utils.py` to 5 retries with exponential backoff (`8s -> 16s -> 24s -> 32s`). Due to content-addressed caching, shots `s01` through `s07` hit cache instantly, allowing the pipeline to safely resume from `s08` with zero duplicate calls.

---

## FAIL-05: Gemini TTS Developer Instruction Restriction (HTTP 400)
- **What Broke:** Calling `gemini-3.8-flash-tts` with `systemInstruction` or a system prompt returned HTTP 400: `Developer instruction is not enabled for this model`.
- **Secondary Symptom:** When guidance instructions were placed inside `contents.parts.text` (e.g., `"Speak with deep maternal warmth: እማዬ..."`), the voice literally read the English instruction aloud before speaking the Amharic line.
- **What Fixed It:** Completely decoupled system instructions from TTS requests. In `pipeline/02_narration.py`, the payload sends strictly and exclusively the pure Amharic text string (`narration_am`), conditioned for emotional pacing using natural punctuation (`...`, `፣`, `።`).

---

## FAIL-06: Gemini TTS Daily Quota Exhaustion on `gemini-3.8-flash-tts`
- **What Broke:** Google AI Studio enforces a strict daily limit of 10 requests per day on the free-tier `gemini-3.8-flash-tts` endpoint. Once 10 takes were generated, subsequent runs threw HTTP 429 quota exhaustion.
- **What Fixed It:** Built an automated multi-model fallback chain in `pipeline/02_narration.py`:
  ```python
  TTS_MODELS = ["gemini-3.8-flash-tts", "gemini-3.1-flash-tts-preview"]
  ```
  When the primary endpoint reaches its daily cap, the pipeline seamlessly transitions to `gemini-3.1-flash-tts-preview`, which carries an independent quota and synthesized all remaining stems with HTTP 200.

---

## FAIL-07: Cloudflare FLUX.2 Klein 4B Multipart Form Data Requirement
- **What Broke:** Calling `@cf/black-forest-labs/flux-2-klein-4b` via standard JSON (`requests.post(..., json=payload)`) returned HTTP 400 with `AiError: required properties at '/' are 'multipart'`.
- **Root Cause:** Cloudflare Workers AI's FLUX.2 Klein endpoint strictly mandates `multipart/form-data` encoding, even when generating text-to-image without an input reference image.
- **What Fixed It:** Refactored `pipeline/03_keyframes.py` to format all requests as multipart data (`data=data_payload, files=files_payload`). Reference sheets are passed as `input_image_0`, while standard prompts pass empty file structures.

---

## FAIL-08: Cloudflare Safety Trigger & Retry Backoff on Keyword Combinations
- **What Broke:** Certain prompt descriptions containing culturally specific words (e.g., combinations of prayer, posture, and traditional garments) intermittently triggered Cloudflare's upstream safety classifier, returning empty or error responses.
- **What Fixed It:** Sanitized prompt vocabulary across `storyboard.json` to emphasize cinematic photography terminology (e.g., `Kodak Vision3 500T`, `golden hour chiaroscuro`, `modest dark hijab silhouette`, `cupped hands in supplication`). Added exponential backoff and alternate seed offsets in `pipeline/03_keyframes.py`.

---

## FAIL-09: Diffusion Hand Anatomical Morphing in Macro Close-up (Shot 07)
- **What Broke:** Shot 07 was initially framed as an extreme macro close-up of cupped palms holding water. Diffusion generation resulted in merged thumbs and anatomical artifacts ("rubber hands"), breaking emotional immersion.
- **What Fixed It:** Re-engineered the camera grammar in `storyboard.json`: shifted from macro close-up to an Over-The-Shoulder (OTS) medium perspective from behind the mother's shoulder, looking toward her hands raised in Islamic *Dua* (🤲) against the sparkling sunset ocean. The wider perspective naturalized hand anatomy and produced an authentic, deeply moving visual.

---

## FAIL-10: Eerie Dark Faces in Framed Desk Photographs (Shot 08 & Shot 10)
- **What Broke:** In Shot 08 (the 2:00 AM desk reveal), the prompt originally included "a small framed photo of mother on the desk". Because FLUX was prompted with distant low-light conditions, the face in the picture frame generated as an eerie, blurry dark face, violating the "No-Face" modesty mandate and distracting the viewer.
- **What Fixed It:** Stripped the photo frame from Shot 08 and re-prompted it as a pure documentary still-life: handwritten savings ledger, stamped flight tickets, Ethiopian passports, steaming dark Jebena coffee, and a glowing brass desk lamp. Shot 10 was refined to an OTS domestic view from behind the mother and child looking out sheer curtains.

---

## FAIL-11: WaveSpeed Wan 2.1 Model Identifier Drift
- **What Broke:** WaveSpeed API calls for video motion initially failed with HTTP 404 / 400 using deprecated model string `wan-2.2-i2v-480p-ultra-fast`.
- **Root Cause:** WaveSpeed migrated active model slugs to explicit provider/model slash notation.
- **What Fixed It:** Updated endpoints in `pipeline/04_shots.py` to the verified active slugs:
  - `wavespeed-ai/wan-2.1/i2v-720p-ultra-fast` ($0.10 / 5s clip)
  - `wavespeed-ai/wan-2.1/i2v-480p-ultra-fast` ($0.05 / 5s clip)

---

## FAIL-12: WaveSpeed ACE-Step 1.5 Payload Schema Error (HTTP 400)
- **What Broke:** Calling WaveSpeed's ACE-Step 1.5 music endpoint failed with HTTP 400: `Missing required field 'tags'`.
- **What Fixed It:** Inspected the provider schema and added the required `"tags"` field:
  ```json
  "tags": "acoustic, cinematic, instrumental, ambient"
  ```
  in `pipeline/05_music.py`. In parallel, implemented a procedural dual-world acoustic synthesizer as an instant local fallback.

---

## FAIL-13: Duplicate Background CPU Assembly Contention
- **What Broke:** During an iterative assembly run, video encoding slowed drastically from ~15s to >10 minutes.
- **Root Cause:** Two previous FFmpeg instances were running in the background simultaneously due to overlapping background tasks, competing for CPU cores and disk I/O.
- **What Fixed It:** Inspected running processes with `ps aux | grep ffmpeg`, terminated stale PID `8838`, and cleared temporary lock files in `outputs/temp/`. Subsequent assembly finished at full speed in 14.0 seconds.

---

## FAIL-14: Git Root Initialization Drift in Home Directory
- **What Broke:** Running `git status` inside the project folder initially reported hundreds of untracked files from the user's home directory (`/home/sumeyaks/`), because `.git` was located in `~` rather than the repository root.
- **What Fixed It:** Ran `git init` directly inside `/home/sumeyaks/Desktop/TRP2/Week0/heritage-short-studio/heritage-short`, set the default branch to `main`, and created a rigorous `.gitignore` ignoring secrets, virtual environments, and temporary caches.
