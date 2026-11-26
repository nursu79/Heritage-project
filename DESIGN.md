# Design Thinking — Audience, Intent & User Tests

## 1. Audience & Emotional Intent (Written Before Generation)
- **Primary Audience:** Ethiopian and East African Muslim young adults (both in Addis Ababa and the global diaspora) and their parents/mothers watching on mobile phones (`9:16` vertical) and family living-room screens (`16:9` horizontal).
- **Cultural & Spiritual Grounding:** Islamic modesty and filial devotion (*Birr al-Walidayn* / *ብር አል-ዋሊደይን*). The mother is portrayed in an elegant, modest hijab with a strict "no-face" poetic cinematography grammar (over-the-shoulder, silhouettes, hands in Dua/blessing), completely eliminating AI uncanny valley artifacts while protecting privacy and religious integrity.
- **Emotional Intent:** Start with quiet wonder and pride—making the viewer believe a child has already taken their mother across the Maldives and Indonesia—then deliver a warm, motivating twist in Shot 8 (`s08`) revealing that the trip is still a dream being earned through nightly hard work, ending on a maternal blessing (*ምርቃት* / *ዱዓ*) and an unshakable promise of gratitude.

---

## 2. Shot-by-Shot Rationale
| Shot | Duration | Purpose in Story Arc |
|---|---|---|
| `s01` | 7.0s | **Hook:** Dawn descent through Maldives clouds; establishes child's intimate whispered promise to Mom. |
| `s02` | 7.5s | **First Dream Reveal:** Turquoise shoreline walk in amber Dirac; visual contrast to years of sacrifice. |
| `s03` | 7.5s | **Intimate Rest:** Overwater wooden bungalow deck; mother gazing across azure lagoon. |
| `s04` | 7.5s | **Geographic Wonder:** Bali emerald volcanic terraces; celebrating her lifelong resilience. |
| `s05` | 7.5s | **Joyful Adventure:** Tour boat cruising emerald waters; white wake and dramatic sea stacks. |
| `s06` | 7.0s | **Golden Passage:** Walking into blazing orange tropical sunset; nostalgic contemplation. |
| `s07` | 7.5s | **Spiritual Climax:** Hands cupped in peaceful *Dua* (🤲) against twilight ocean; maternal prayer. |
| `s08` | 7.5s | **The Twist:** Abrupt cut to 2:00 AM Addis Ababa desk: savings notebook, passports, tickets, steaming coffee. |
| `s09` | 7.5s | **The Reality:** Child typing flight schedules and code late night; grounding love in disciplined labor. |
| `s10` | 8.5s | **Resolution:** Addis dawn interior; mother's hand resting on child's shoulder in eternal blessing. |

---

## 3. User Test #1 — Radio Cut (`outputs/radio_cut.mp4`)
*Tested on 2026-11-26 with three native Amharic speakers from the target audience:*

- **Participant 1: Hana M. (24, Ethiopian Diaspora Student in Toronto)**
  - *Feedback:* "When the narrator says *'እውነቱ ግን እማዬ... ገና አውሮፕላን አልተሳፈርንም'* (The truth is, Mom... we haven't boarded that plane yet), my heart dropped. It felt so real. But the cut in the audio happened too fast—give me a breath to realize what just happened."
  - *Action Taken:* Added an explicit 0.8s acoustic silence and breath pause before Shot 08's narration in `storyboard.json`, letting the sound of the ocean fade before the Addis desk room tone begins.

- **Participant 2: Fatima A. (52, Ethiopian Mother living in Addis Ababa)**
  - *Feedback:* "The Amharic is very respectful and sweet. The phrase *'የገነት በር'* (gates of Jannah beneath your feet) touched me deeply. Please make sure the voice sounds like a humble child speaking to their mother, not like a radio news anchor."
  - *Action Taken:* Softened the vocal pacing in `pipeline/02_narration.py` by introducing Ellipsis (`...`) pauses between phrases, allowing the Gemini voice model to deliver a tender, conversational cadence.

- **Participant 3: Yonas K. (29, Independent Video Editor & Motion Designer)**
  - *Feedback:* "The English subtitles are timed nicely, but in 9:16 vertical mode, make sure the subtitles don't sit too low where the TikTok / Reel description overlays them."
  - *Action Taken:* Raised the 9:16 vertical subtitle margin to `MarginV=180` in `pipeline/06_assemble.py`, placing text precisely inside the broadcast-safe mobile viewing area.

---

## 4. User Test #2 — Near-Final Cut (`outputs/final_9x16.mp4` / `final_16x9.mp4`)
*Tested on 2026-11-26 with the visual and audio master cuts:*

- **Participant 1: Hana M. (24, Diaspora Student)**
  - *Feedback:* "The desk scene with the Ethiopian passports, handwritten savings ledger, and steaming Jebena coffee is incredible. It makes the ending so triumphant because now I want them to take that trip even more."
  - *Action Taken:* Kept Shot 08 as a pure evidentiary still-life without any distracting photo frames to preserve complete emotional clarity.

- **Participant 2: Fatima A. (52, Ethiopian Mother)**
  - *Feedback:* "I am so happy she is filmed from behind and in silhouette with her hijab. In our culture and faith, this shows dignity and modesty. The hands in Dua against the sunset made me pray for my own children."
  - *Action Taken:* Maintained strict "No-Face" poetic framing across all 10 keyframes and clips.

- **Participant 3: Yonas K. (29, Video Editor)**
  - *Feedback:* "The film grain and color grade make the generative video clips feel like genuine 35mm Kodak film rather than cheap AI motion. The audio ducking is spot-on—the music never overpowers the voice."
  - *Action Taken:* Locked the FFmpeg 35mm optical release-print emulation (`noise=alls=6`, `eq=contrast=1.03`, `24fps`) and dual-pass EBU R128 loudness normalization at `-14.0 LUFS`.
