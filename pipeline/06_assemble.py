import json
import re
import subprocess
import time
from pathlib import Path
from pipeline.utils import OUTPUTS_DIR, log_run

AUDIO_DIR = OUTPUTS_DIR / "audio"
CLIPS_DIR = OUTPUTS_DIR / "clips"
TEMP_DIR = OUTPUTS_DIR / "temp"


def format_srt_time(seconds: float) -> str:
    hrs = int(seconds // 3600)
    mins = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    ms = int(round((seconds - int(seconds)) * 1000))
    return f"{hrs:02d}:{mins:02d}:{secs:02d},{ms:03d}"


def build_timeline_and_srt(sb: dict, narration_durations: dict) -> tuple[list, Path]:
    srt_path = TEMP_DIR / "subtitles_en.srt"
    timeline = []
    cursor = 0.0
    srt_lines = []

    for idx, shot in enumerate(sb["shots"], start=1):
        sid = shot["shot_id"]
        narr_dur = narration_durations.get(sid, 0.0)
        # Ensure shot holds at least 0.6s longer than its spoken Amharic line
        shot_dur = max(shot["duration_sec"], narr_dur + 0.6)
        start_t = cursor
        end_t = cursor + shot_dur

        timeline.append({
            "shot_id": sid,
            "start": start_t,
            "end": end_t,
            "duration": shot_dur,
            "narr_duration": narr_dur,
            "subtitle_en": shot["subtitle_en"],
        })

        sub_start = start_t + 0.2
        sub_end = max(sub_start + 1.5, min(end_t - 0.15, start_t + narr_dur + 0.35))
        srt_lines.append(f"{idx}\n{format_srt_time(sub_start)} --> {format_srt_time(sub_end)}\n{shot['subtitle_en']}\n")
        cursor = end_t

    srt_path.write_text("\n".join(srt_lines), encoding="utf-8")
    return timeline, srt_path


def build_voice_track(timeline: list, total_dur: float) -> Path:
    voice_track = TEMP_DIR / "voice_full.wav"
    inputs = []
    filter_parts = []
    mix_labels = []

    for i, item in enumerate(timeline):
        wav = AUDIO_DIR / f"narration_{item['shot_id']}.wav"
        inputs.extend(["-i", str(wav)])
        delay_ms = int(round((item["start"] + 0.2) * 1000))
        filter_parts.append(f"[{i}:a]aresample=48000,adelay={delay_ms}|{delay_ms}[v{i}]")
        mix_labels.append(f"[v{i}]")

    filter_parts.append(
        f"{''.join(mix_labels)}amix=inputs={len(timeline)}:normalize=0:dropout_transition=0,"
        f"apad=whole_dur={total_dur:.3f}[voice_out]"
    )
    cmd = ["ffmpeg", "-y", *inputs, "-filter_complex", ";".join(filter_parts), "-map", "[voice_out]", "-ar", "48000", "-ac", "2", str(voice_track)]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return voice_track


def mix_and_loudnorm(voice_wav: Path, music_wav: Path, total_dur: float, target_lufs: float) -> Path:
    ducked_wav = TEMP_DIR / "mix_ducked.wav"
    final_audio = TEMP_DIR / "mix_master_lufs.wav"

    # Sidechain ducking: music ducks smoothly whenever Amharic narration speaks
    fc = (
        f"[0:a]aresample=48000,asplit=2[voice_main][voice_sc];"
        f"[1:a]aresample=48000,atrim=0:{total_dur:.3f},volume=0.35[music_trim];"
        f"[music_trim][voice_sc]sidechaincompress=threshold=0.02:ratio=6:attack=300:release=1500[music_ducked];"
        f"[voice_main][music_ducked]amix=inputs=2:normalize=0[mixed]"
    )
    subprocess.run(
        ["ffmpeg", "-y", "-i", str(voice_wav), "-i", str(music_wav), "-filter_complex", fc, "-map", "[mixed]", "-ar", "48000", "-ac", "2", str(ducked_wav)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Two-pass EBU R128 loudness normalization to target_lufs (-14 LUFS, true peak -1.0 dB)
    pass1 = subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(ducked_wav),
            "-af", f"loudnorm=I={target_lufs}:TP=-1.0:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    match = re.search(r"\{[\s\S]*\}", pass1.stderr)
    if match:
        stats = json.loads(match.group(0))
        ln_filter = (
            f"loudnorm=I={target_lufs}:TP=-1.0:LRA=11:"
            f"measured_I={stats['input_i']}:measured_LRA={stats['input_lra']}:"
            f"measured_TP={stats['input_tp']}:measured_thresh={stats['input_thresh']}:"
            f"offset={stats['target_offset']}:linear=true"
        )
    else:
        ln_filter = f"loudnorm=I={target_lufs}:TP=-1.0:LRA=11"

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(ducked_wav), "-af", ln_filter, "-ar", "48000", "-ac", "2", str(final_audio)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    return final_audio


def render_end_card(out_mp4: Path, width: int, height: int, fps: int, text: str, duration: float = 3.0) -> None:
    safe_text = text.replace(":", "\\:").replace("'", "")
    vf = (
        f"drawtext=text='{safe_text}':fontcolor=white:fontsize={max(24, width // 42)}:"
        f"x=(w-text_w)/2:y=(h-text_h)/2:box=1:boxcolor=black@0.6:boxborderw=16"
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", f"color=c=#10141A:s={width}x{height}:r={fps}:d={duration}",
            "-vf", vf,
            "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-pix_fmt", "yuv420p",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def assemble_aspect(
    timeline: list,
    srt_path: Path,
    master_audio: Path,
    out_mp4: Path,
    width: int,
    height: int,
    fps: int,
    end_card_text: str,
    is_radio: bool = False,
) -> None:
    concat_list = TEMP_DIR / f"concat_{width}x{height}.txt"
    scaled_clips = []

    for item in timeline:
        sid = item["shot_id"]
        dur = item["duration"]
        seg_out = TEMP_DIR / f"seg_{sid}_{width}x{height}.mp4"
        if is_radio:
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-f", "lavfi", "-i", f"color=c=#0D1117:s={width}x{height}:r={fps}:d={dur:.3f}",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "22", "-pix_fmt", "yuv420p",
                    str(seg_out),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        else:
            src_clip = CLIPS_DIR / f"{sid}.mp4"
            # Center-crop scaling + Lemo-Opuscar 35mm optical release-print emulation (Kodak Vision3 grain & color tone)
            vf = (
                f"scale={width}:{height}:force_original_aspect_ratio=increase,crop={width}:{height},"
                f"eq=contrast=1.03:brightness=0.01:saturation=1.04,"
                f"noise=alls=6:allf=t+u,fps={fps},format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-i", str(src_clip),
                    "-vf", vf,
                    "-t", f"{dur:.3f}",
                    "-c:v", "libx264", "-preset", "medium", "-crf", "18",
                    str(seg_out),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        scaled_clips.append(seg_out)

    end_card = TEMP_DIR / f"endcard_{width}x{height}.mp4"
    render_end_card(end_card, width, height, fps, end_card_text, duration=3.0)
    scaled_clips.append(end_card)

    concat_list.write_text("\n".join([f"file '{p.resolve()}'" for p in scaled_clips]), encoding="utf-8")
    silent_concat = TEMP_DIR / f"silent_{width}x{height}.mp4"
    subprocess.run(
        ["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(concat_list), "-c", "copy", str(silent_concat)],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    # Burn in English subtitles inside vertical/horizontal safe area
    margin_v = 180 if height > width else 60
    font_size = 18 if height > width else 22
    srt_escaped = str(srt_path.resolve()).replace("\\", "/").replace(":", "\\:")
    sub_style = f"FontName=Arial,FontSize={font_size},PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BackColour=&H66000000,BorderStyle=3,Outline=1,Shadow=0,MarginV={margin_v}"

    subprocess.run(
        [
            "ffmpeg", "-y",
            "-i", str(silent_concat),
            "-i", str(master_audio),
            "-vf", f"subtitles='{srt_escaped}':force_style='{sub_style}'",
            "-c:v", "libx264", "-preset", "medium", "-crf", "18",
            "-c:a", "aac", "-b:a", "192k",
            "-shortest",
            str(out_mp4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


def run_assemble(sb: dict, narration_durations: dict, music_wav: Path, mode: str = "final") -> None:
    t0 = time.perf_counter()
    timeline, srt_path = build_timeline_and_srt(sb, narration_durations)
    body_dur = timeline[-1]["end"]
    total_dur = body_dur + 3.0  # +3.0s AI disclosure end card

    voice_wav = build_voice_track(timeline, total_dur)
    master_audio = mix_and_loudnorm(voice_wav, music_wav, total_dur, sb["target_lufs"])

    if mode == "radio":
        out_radio = OUTPUTS_DIR / "radio_cut.mp4"
        assemble_aspect(
            timeline, srt_path, master_audio, out_radio,
            width=1080, height=1920, fps=sb["fps"],
            end_card_text=sb["end_card_text"], is_radio=True
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        log_run("assemble", "radio_cut", "local_ffmpeg", "ffmpeg_radio_9x16", {"duration": round(total_dur, 2)}, None, latency_ms, 0.0, False, "ok")
        print(f"[assemble] Radio cut ready -> {out_radio} ({total_dur:.1f}s, {latency_ms}ms)")
    else:
        out_16x9 = OUTPUTS_DIR / "final_16x9.mp4"
        out_9x16 = OUTPUTS_DIR / "final_9x16.mp4"
        assemble_aspect(
            timeline, srt_path, master_audio, out_16x9,
            width=1920, height=1080, fps=sb["fps"],
            end_card_text=sb["end_card_text"], is_radio=False
        )
        assemble_aspect(
            timeline, srt_path, master_audio, out_9x16,
            width=1080, height=1920, fps=sb["fps"],
            end_card_text=sb["end_card_text"], is_radio=False
        )
        latency_ms = int((time.perf_counter() - t0) * 1000)
        log_run("assemble", "final_exports", "local_ffmpeg", "ffmpeg_dual_aspect_lufs", {"duration": round(total_dur, 2), "lufs": sb["target_lufs"]}, None, latency_ms, 0.0, False, "ok")
        print(f"[assemble] Final exports ready -> {out_16x9} & {out_9x16} ({total_dur:.1f}s, {latency_ms}ms)")
