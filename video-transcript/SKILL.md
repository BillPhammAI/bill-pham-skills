---
name: video-transcript
description: Get the transcript of a Facebook or Instagram video/reel from its link. Facebook first tries the platform's own subtitle track (manual, then automatic); otherwise — and always for Instagram, which exposes no subtitle tracks — the audio is downloaded with yt-dlp and transcribed LOCALLY with faster-whisper. The transcript is ALWAYS in the video's original language, never translated. Use when the user pastes a Facebook/Instagram video link and wants what is said in it. Threads is NOT supported in this version.
---

# Video Transcript (Facebook + Instagram)

One command:

```
~/workspace/custom-skills/video-transcript/.venv/bin/python \
  ~/workspace/custom-skills/video-transcript/scripts/transcript.py "<url>" [--json]
```

Options: `--model tiny|base|small|medium` (default `small`), `--lang vi|en|...`
(default auto-detect), `--subs-only` (fail instead of transcribing),
`--whisper-only` (skip the subtitle tier), `--out-dir <dir>`.

Output lands in `~/workspace/transcripts/<platform>-<videoid>/`:
`transcript.txt` (with a header naming the source) and `transcript.srt`
when the Whisper tier produced timestamps.

## Rules

- **Original language only.** This skill never translates. If the user wants
  a translation, that is a separate, explicit step after the transcript
  exists — say so, don't fold it in silently.
- **Always report the source tier.** "Platform subtitles (manual/automatic)"
  is the creator's/Meta's own text; "whisper-small (local)" is machine
  transcription and can contain errors, especially with noise, music or
  overlapping speech. The header inside transcript.txt records it too.
- Facebook subtitle tracks exist only when the uploader enabled them; many
  videos hard-burn text into the picture — then the Whisper tier is the only
  route, and it transcribes SPEECH, not burned-in text.
- Instagram exposes no subtitle tracks at all — expect the Whisper tier.
- Everything runs locally: audio is downloaded to a temp dir, transcribed on
  this machine, never sent to a third-party transcription service.
- Environment: run with `TMPDIR=~/workspace/.tmp` and
  `HF_HOME=~/workspace/.hf-cache` (the script defaults HF_HOME itself).
  /tmp is a small tmpfs here and pip/model downloads overflow it.
- Speed on this VM (1.5 CPU): Whisper `small` is slower than real time on
  long videos. For a quick look at a long video use `--model base`; for
  accuracy-critical work use `--model medium` and warn the user it takes
  a while. Subtitle-tier results are near-instant.
- Instagram occasionally demands login cookies (rate limits, restricted
  posts). This skill does NOT use the user's cookies — report the failure
  instead of asking for them.
- Threads links: refuse politely — not in this version (decided 2026-12-09,
  option B). Do not improvise a Threads route.

## Setup (first run on a new machine)

```
python3 -m venv .venv
TMPDIR=<workspace>/.tmp .venv/bin/pip install --no-cache-dir "yt-dlp==2026.12.06" "faster-whisper==1.2.1"
```

`ffmpeg` must be on PATH. The Whisper model downloads once (~0.5 GB for
`small`) into `HF_HOME`.
