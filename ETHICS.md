# Ethics, Consent, Licensing & Provenance Plan

## 1. Likeness & Voice Consent Record (Mandatory Grading Gate)
- **Consent Status:** **100% Compliant — No unconsented real person's face, likeness, or cloned voice is used.**
- **Islamic Modesty & Dignity Protections:**
  - In alignment with Islamic values, family privacy, and personal modesty, the film strictly enforces a **"No-Face" Cinematographic Grammar**.
  - No real, synthetic, or generative female faces are depicted. The mother is portrayed exclusively through dignified modest attire (flowing dark/earth-toned Dirac and Hijab), over-the-shoulder (OTS) perspectives, golden-hour contre-jour silhouettes, and tactile cutaways (hands cupped in *Dua* / supplication, hands resting on balcony rail, hand of blessing on child's shoulder).
  - All visual assets are generated from archetypal, culturally authentic creative prompts rather than personal photographs or biometric data.
  - All Amharic narration is synthesized using Google Gemini's standard pre-built voice persona (`Aoede`) via `gemini-3.8-flash-tts` / `gemini-3.1-flash-tts-preview`—zero voice cloning or likeness capture was performed.

---

## 2. Model & Output Licences (Verified 2026-11-26)
- **Google Gemini API (`gemini-3.8-flash-tts`, `gemini-3.1-flash-tts-preview`, `gemini-3.8-flash`):** Google Terms of Service stipulate that Google claims no copyright or proprietary ownership over generated outputs.
- **Black Forest Labs `FLUX.2 [klein] 4B` (`@cf/black-forest-labs/flux-2-klein-4b` via Cloudflare Workers AI):** Released under the permissive **Apache 2.0 License** (commercial and non-commercial usage permitted). *Note: The 9B variant was deliberately avoided as it carries non-commercial restrictions.*
- **WaveSpeed Wan 2.1 I2V (`wavespeed-ai/wan-2.1/i2v-720p-ultra-fast` / `480p`):** Open weights released under the **Apache 2.0 License**; no rights claimed on generated video frames.
- **ACE-Step 1.5 Music:** Open weights released under the **MIT License**; requests clear AI generation disclosure.
- **FFmpeg:** Compiled under LGPL/GPL; deterministic local audio/video digital signal processing.

---

## 3. AI Disclosure & Provenance
- **In-Film End Card:** Both `outputs/final_16x9.mp4` and `outputs/final_9x16.mp4` culminate in a mandatory 3.0-second full-screen transparency end card:
  ```
  Made with AI: Gemini 3.8 Flash TTS, FLUX.2 klein, Wan 2.1 & FFmpeg
  ```
- **Broadcast & Social Media Labelling:** When publishing to online platforms (YouTube, TikTok, Instagram, X), the native "Altered or synthetic content / Made with AI" disclosure toggle is enabled.
- **Metadata Integrity:** FFmpeg encodes clean container metadata preserving rendering pipeline provenance.

---

## 4. Privacy & Free-Tier Data Protection
- Free-tier API requests to public foundation models may be retained for quality auditing. Accordingly, zero confidential personal records, bank account numbers, physical home addresses, or private family identities were transmitted in prompt payloads. All story references to Addis Ababa, the Maldives, and Indonesia remain culturally authentic yet privacy-preserving.
