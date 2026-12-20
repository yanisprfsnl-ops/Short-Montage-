#!/usr/bin/env python3
"""shorts-montage: assemble AI-generated (or any) talking clips into a vertical 9:16 short.

Word-by-word subtitles (faster-whisper), speaker name tags, hook banner, retention cards,
progress bar, end card, optional ducked background music. Free and offline after the
Whisper model download. Requires ffmpeg (with libass) and `pip install faster-whisper`.

Usage:
    python3 shorts_montage.py project/            # reads project/montage.json
    python3 shorts_montage.py project/ --dry-run  # only writes the .ass subtitles
"""
import argparse
import json
import os
import re
import subprocess
import sys

W, H, FPS = 720, 1280, 30


def run(cmd):
    subprocess.run(cmd, check=True)


def duration(path):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path])
    return float(out)


def load_audio(path, sr=16000):
    """Decode audio with ffmpeg (avoids PyAV version issues) -> float32 mono array."""
    import numpy as np
    raw = subprocess.check_output(["ffmpeg", "-nostdin", "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"])
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def ts(x):
    x = max(0.0, x)
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def ass_header(font):
    styles = [
        # name, size, primary, outline(box colour when BorderStyle=3), back, border style, outline, shadow, alignment, marginV
        ("W", 104, "&H00FFFFFF", "&H00000000", "&H64000000", 1, 8, 3, 2, 330),  # spoken words
        ("N", 50, "&H0000E5FF", "&H00000000", "&H64000000", 1, 5, 2, 2, 460),   # speaker name
        ("T", 96, "&H00FFFFFF", "&H00000000", "&H96000000", 3, 6, 0, 8, 170),   # title (no hook)
        ("H", 84, "&H00FFFFFF", "&H001A1AE0", "&H00000000", 3, 14, 0, 8, 150),  # hook: white on red box
        ("P", 44, "&H0000E5FF", "&H00000000", "&H96000000", 1, 4, 0, 8, 70),    # small part label above hook
        ("C", 70, "&H00000000", "&H0000E5FF", "&H00000000", 3, 12, 0, 8, 170),  # retention card: black on yellow
        ("F", 110, "&H0000E5FF", "&H00000000", "&H96000000", 1, 8, 3, 5, 0),    # end card
    ]
    lines = ["[Script Info]", "ScriptType: v4.00+", f"PlayResX: {W}", f"PlayResY: {H}", "", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding"]
    for n, size, prim, outl, back, bs, ol, sh, al, mv in styles:
        lines.append(f"Style: {n},{font},{size},{prim},&H00FFFFFF,{outl},{back},0,0,0,0,100,100,1,0,{bs},{ol},{sh},{al},60,60,{mv},1")
    lines += ["", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    return lines


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project", help="folder containing montage.json and the clips")
    ap.add_argument("--whisper-model", default="small", help="faster-whisper model size (tiny, base, small, medium)")
    ap.add_argument("--dry-run", action="store_true", help="only build the subtitles file")
    args = ap.parse_args()

    D = os.path.abspath(args.project)
    P = json.load(open(os.path.join(D, "montage.json"), encoding="utf-8"))
    lang = P.get("langue", "fr")
    font = P.get("police", "Anton")
    work = os.path.join(D, "work"); os.makedirs(work, exist_ok=True)

    from faster_whisper import WhisperModel
    model = WhisperModel(args.whisper_model, compute_type="int8")

    t, segs, events, starts = 0.0, [], [], []
    xf = float(P.get("fondu", 0.0))  # crossfade between clips, seconds (0 = hard cut)
    hold_end = P.get("fin_duree", 2.0)
    clips = P["clips"]
    for i, c in enumerate(clips):
        f = os.path.join(D, c["file"])
        a = c.get("start", 0.0)
        end = c.get("end") or duration(f)
        d = end - a
        last = i == len(clips) - 1
        hold = hold_end if last else 0.0
        starts.append(t)
        seg = os.path.join(work, f"seg{i:02d}.mp4")
        vf = f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS},setsar=1"
        for box in c.get("flou", []):  # [x, y, w, h] areas to blur out (e.g. stray generated text)
            vf += f",delogo=x={box[0]}:y={box[1]}:w={box[2]}:h={box[3]}"
        if hold:
            vf += f",tpad=stop_mode=clone:stop_duration={hold}"
        af = "aresample=44100,aformat=channel_layouts=stereo" + (f",apad=pad_dur={hold}" if hold else "")
        if not args.dry_run:
            run(["ffmpeg", "-nostdin", "-y", "-v", "error", "-ss", str(a), "-t", str(d), "-i", f, "-vf", vf, "-af", af,
                 "-t", str(d + hold), "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-c:a", "aac", "-b:a", "192k", seg])
        segs.append(seg)

        s, _ = model.transcribe(load_audio(f), language=lang, word_timestamps=True)
        words = [w for x in s for w in x.words if a - 0.05 <= w.start < a + d]
        fix = c.get("fix", {})
        for k, w in enumerate(words):
            txt = fix.get(w.word.strip(), w.word.strip())
            txt = re.sub(r"[.,:…]+$", "", txt).upper()
            if not re.search(r"\w", txt):
                continue
            st = t + w.start - a
            en = t + (words[k + 1].start - a if k + 1 < len(words) else min(w.end - a + 0.4, d))
            events.append(f"Dialogue: 1,{ts(st)},{ts(max(en, st + 0.1))},W,,0,0,0,,{{\\fscx80\\fscy80\\t(0,90,\\fscx100\\fscy100)}}{txt}")
        who = [(0.0, c["who"])] + [tuple(x) for x in c.get("who_at", [])] if c.get("who") else []
        for j, (s0, name) in enumerate(who):
            s1 = who[j + 1][0] if j + 1 < len(who) else a + d
            if s0 - a < d:
                events.append(f"Dialogue: 0,{ts(t + max(0, s0 - a))},{ts(t + s1 - a - 0.02)},N,,0,0,0,,{name}")
        t += d + hold - (xf if not last else 0.0)

    total = t
    if P.get("hook"):
        hd = P.get("hook_duree", 3.0)
        events.append(f"Dialogue: 3,{ts(0)},{ts(hd)},H,,0,0,0,,{{\\fscx60\\fscy60\\t(0,140,\\fscx108\\fscy108)\\t(140,240,\\fscx100\\fscy100)\\fad(0,200)}}{P['hook']}")
        if P.get("titre"):
            events.append(f"Dialogue: 2,{ts(0)},{ts(hd)},P,,0,0,0,,{P['titre']}")
    elif P.get("titre"):
        events.append(f"Dialogue: 2,{ts(0)},{ts(2.6)},T,,0,0,0,,{{\\fad(0,250)}}{P['titre']}")
    for card in P.get("cartes", []):
        st = starts[card["clip"]] + card.get("at", 0.0)
        events.append(f"Dialogue: 3,{ts(st)},{ts(st + card.get('dur', 2.2))},C,,0,0,0,,{{\\fscx70\\fscy70\\t(0,120,\\fscx100\\fscy100)\\fad(0,150)}}{card['texte']}")
    if P.get("fin"):
        events.append(f"Dialogue: 2,{ts(total - hold_end)},{ts(total)},F,,0,0,0,,{{\\fad(200,0)}}{P['fin']}")

    subs = os.path.join(work, "subs.ass")
    open(subs, "w", encoding="utf-8").write("\n".join(ass_header(font) + events) + "\n")
    if args.dry_run:
        print("subtitles:", subs); return
    open(os.path.join(work, "segs.txt"), "w").write("".join(f"file '{x}'\n" for x in segs))
    # join segments (hard cuts or crossfades) into one file
    joined = os.path.join(work, "joined.mp4")
    if xf > 0 and len(segs) > 1:
        cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error"]
        for x in segs:
            cmd += ["-i", x]
        fc, vl, al = [], "[0:v]", "[0:a]"
        for k in range(1, len(segs)):
            fc.append(f"{vl}[{k}:v]xfade=transition=fade:duration={xf}:offset={starts[k]:.3f}[v{k}]")
            fc.append(f"{al}[{k}:a]acrossfade=d={xf}:c1=tri:c2=tri[a{k}]")
            vl, al = f"[v{k}]", f"[a{k}]"
        cmd += ["-filter_complex", ";".join(fc), "-map", vl, "-map", al, "-c:v", "libx264", "-preset", "veryfast",
                "-crf", "18", "-c:a", "aac", "-b:a", "192k", joined]
    else:
        cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", os.path.join(work, "segs.txt"), "-c", "copy", joined]
    run(cmd)

    fade = total - 0.6
    bar = P.get("barre", True)
    vchain = f"[0:v]subtitles='{subs}',fade=t=out:st={fade:.2f}:d=0.6"
    vchain += (f"[v0];color=c=0x00E5FF:s={W}x12:r={FPS}[bar];[v0][bar]overlay=x='-W+W*t/{total:.2f}':y={H}-12:shortest=1[v]" if bar else "[v]")
    out = os.path.join(D, P.get("sortie", "short.mp4"))
    cmd = ["ffmpeg", "-nostdin", "-y", "-v", "error", "-i", joined]
    music = P.get("musique")
    if music:
        cmd += ["-stream_loop", "-1", "-i", os.path.join(D, music)]
        achain = (f"[1:a]volume={P.get('musique_volume', 0.16)},afade=t=in:d=0.5[m];[0:a]asplit[d][sc];"
                  "[m][sc]sidechaincompress=threshold=0.03:ratio=5:attack=15:release=350[md];"
                  f"[d][md]amix=inputs=2:duration=first:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=9,afade=t=out:st={fade:.2f}:d=0.6[a]")
    else:  # no music: add a trending sound later inside TikTok
        achain = f"[0:a]loudnorm=I=-14:TP=-1.5:LRA=9,afade=t=out:st={fade:.2f}:d=0.6[a]"
    cmd += ["-filter_complex", vchain + ";" + achain, "-map", "[v]", "-map", "[a]", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
    run(cmd)
    print(f"OK {out} ({total:.1f} s)")


if __name__ == "__main__":
    sys.exit(main())
