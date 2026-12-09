# video-transcript

A Muse skill that turns a **Facebook or Instagram video link** into a text
transcript — **in the video's original language, never translated**.

## How it works

1. **Facebook, tier 1:** if the video has a platform subtitle track
   (uploaded by the creator, or Meta's automatic captions), yt-dlp downloads
   it and the transcript is that text, verbatim.
2. **Tier 2 (Instagram always; Facebook when no track exists):** yt-dlp
   downloads the audio, ffmpeg normalizes it, and
   [faster-whisper](https://github.com/SYSTRAN/faster-whisper) transcribes it
   **locally on your machine** — no audio is sent to any cloud service.

Every output file states which tier produced it, so you know whether you are
reading the platform's own captions or a machine transcription.

## Setup

```sh
python3 -m venv .venv
.venv/bin/pip install --no-cache-dir "yt-dlp==2026.12.06" "faster-whisper==1.2.1"
# ffmpeg must be on PATH; the Whisper model (~0.5 GB for `small`) downloads on first use
```

## Usage

```sh
.venv/bin/python scripts/transcript.py "https://www.facebook.com/reel/<id>"
.venv/bin/python scripts/transcript.py "https://www.instagram.com/reel/<code>/" --model small
```

Options: `--model tiny|base|small|medium`, `--lang <code>` (default
auto-detect), `--subs-only`, `--whisper-only`, `--out-dir <dir>`, `--json`.

Output: `~/workspace/transcripts/<platform>-<id>/transcript.txt`
(plus `transcript.srt` for Whisper results).

## Notes & limits

- Public videos only, no login and no cookies. Instagram sometimes refuses
  downloads under rate limiting — retry later.
- Whisper quality depends on the audio: clear speech transcribes well;
  noisy, musical or multi-speaker audio degrades. `medium` is more accurate
  and much slower than `small` on CPU.
- Threads is not supported in this version.
- yt-dlp and faster-whisper are third-party open-source projects (MIT /
  Unlicense-style terms as published by their authors); this skill is a thin
  orchestration around them.
