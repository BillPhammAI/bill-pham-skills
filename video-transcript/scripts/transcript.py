#!/usr/bin/env python3
"""video-transcript — transcript for Facebook / Instagram videos.

Tier 1 (Facebook only): the platform's own subtitle track via yt-dlp
(--write-subs, then --write-auto-subs). Tier 2: yt-dlp downloads the audio,
ffmpeg normalizes it, faster-whisper transcribes it LOCALLY.

The transcript is ALWAYS kept in the video's original language.
This tool never translates.

Run with the skill venv python (yt-dlp + faster-whisper installed there).
Threads is intentionally not handled in this version.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

WS = Path.home() / "workspace"
os.environ.setdefault("HF_HOME", str(WS / ".hf-cache"))
TMP = WS / ".tmp"
if TMP.exists():
    tempfile.tempdir = str(TMP)

YTDLP = Path(sys.executable).with_name("yt-dlp")


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def detect_platform(url):
    u = url.lower()
    if "facebook.com" in u or "fb.watch" in u or "fb.gg" in u:
        return "facebook"
    if "instagram.com" in u:
        return "instagram"
    if "threads." in u:
        sys.exit("ERROR: Threads is not supported in this version "
                 "(Facebook + Instagram only).")
    sys.exit(f"ERROR: unsupported URL: {url}")


def video_id(url, platform):
    if platform == "instagram":
        m = re.search(r"/(?:reel|p|tv)/([A-Za-z0-9_-]+)", url)
        return m.group(1) if m else "ig"
    m = re.search(r"(\d{6,})", url)
    return m.group(1) if m else "fb"


# ---------- subtitle helpers ----------

def srt_to_text(path):
    lines, seen = [], set()
    for raw in Path(path).read_text(encoding="utf-8", errors="replace").splitlines():
        s = raw.strip()
        if not s or s.isdigit() or "-->" in s:
            continue
        s = re.sub(r"<[^>]+>", "", s)
        if s not in seen:  # drop rolling-caption duplicates
            seen.add(s)
            lines.append(s)
    return "\n".join(lines)


def vtt_to_srt_text(path):
    return srt_to_text(path)  # same line filtering works for our purposes


def try_subtitles(url, out_dir):
    """Return (text, lang, kind) or None. kind: manual|automatic."""
    for kind, flag in (("manual", "--write-subs"), ("automatic", "--write-auto-subs")):
        work = Path(tempfile.mkdtemp(prefix="subs-"))
        r = run([str(YTDLP), flag, "--skip-download", "--sub-langs", "all",
                 "-o", str(work / "v.%(ext)s"), url])
        files = sorted(work.glob("v*.srt")) + sorted(work.glob("v*.vtt"))
        if files:
            f = files[0]
            lang = f.stem.split(".")[-1] if "." in f.stem else ""
            text = vtt_to_srt_text(f)
            if len(text.strip()) >= 20:
                return text, lang, kind
    return None


# ---------- whisper tier ----------

def download_audio(url, work):
    r = run([str(YTDLP), "-f", "bestaudio/best", "--no-playlist",
             "-o", str(work / "audio.%(ext)s"), url])
    files = [p for p in work.glob("audio.*") if p.suffix not in (".part",)]
    if not files:
        sys.exit(f"ERROR: yt-dlp could not download audio.\n{r.stderr[-500:]}")
    return files[0]


def to_wav16k(src, dst):
    r = run(["ffmpeg", "-y", "-v", "error", "-i", str(src),
             "-ac", "1", "-ar", "16000", str(dst)])
    if r.returncode != 0:
        sys.exit(f"ERROR: ffmpeg failed: {r.stderr[-300:]}")


def read_wav_numpy(path):
    import wave
    import numpy as np
    with wave.open(str(path), "rb") as w:
        frames = w.readframes(w.getnframes())
        audio = np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0
    return audio


def fmt_ts(sec):
    ms = int(round(sec * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def whisper_transcribe(wav_path, model_size, lang):
    from faster_whisper import WhisperModel
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    audio = read_wav_numpy(wav_path)
    segments, info = model.transcribe(
        audio, language=(lang or None), vad_filter=True, beam_size=1)
    segs = list(segments)
    text = "\n".join(s.text.strip() for s in segs if s.text.strip())
    srt = ""
    for i, s in enumerate(segs, 1):
        if s.text.strip():
            srt += f"{i}\n{fmt_ts(s.start)} --> {fmt_ts(s.end)}\n{s.text.strip()}\n\n"
    return text, srt, info.language, info.duration


# ---------- main ----------

def main():
    p = argparse.ArgumentParser(prog="transcript")
    p.add_argument("url")
    p.add_argument("--model", default="small", help="whisper model: tiny|base|small|medium")
    p.add_argument("--lang", default="", help="force language (default: auto-detect)")
    p.add_argument("--subs-only", action="store_true")
    p.add_argument("--whisper-only", action="store_true")
    p.add_argument("--out-dir", default="")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    platform = detect_platform(args.url)
    vid = video_id(args.url, platform)
    out_dir = Path(args.out_dir) if args.out_dir else WS / "transcripts" / f"{platform}-{vid}"
    out_dir.mkdir(parents=True, exist_ok=True)

    source = language = None
    text = srt = ""

    if platform == "facebook" and not args.whisper_only:
        got = try_subtitles(args.url, out_dir)
        if got:
            text, language, kind = got
            source = f"platform subtitles ({kind})"

    if not text:
        if args.subs_only:
            sys.exit("ERROR: no platform subtitle track found for this video.")
        work = Path(tempfile.mkdtemp(prefix="vt-"))
        audio = download_audio(args.url, work)
        wav = work / "audio16k.wav"
        to_wav16k(audio, wav)
        text, srt, language, duration = whisper_transcribe(wav, args.model, args.lang)
        source = f"whisper-{args.model} (local)"
    else:
        duration = None

    header = (f"URL: {args.url}\nPlatform: {platform}\nSource: {source}\n"
              f"Language: {language}\nNote: original language only, never translated.\n"
              f"{'-' * 60}\n")
    (out_dir / "transcript.txt").write_text(header + text + "\n", encoding="utf-8")
    if srt:
        (out_dir / "transcript.srt").write_text(srt, encoding="utf-8")

    result = {"platform": platform, "source": source, "language": language,
              "chars": len(text), "duration_sec": duration,
              "transcript": str(out_dir / "transcript.txt")}
    if args.json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(f"[{platform}] source={source} lang={language} chars={len(text)}")
        print(f"-> {out_dir / 'transcript.txt'}")
        print(text[:600])


if __name__ == "__main__":
    main()
