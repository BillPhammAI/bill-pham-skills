#!/usr/bin/env python3
"""Clone giọng tiếng Việt của chính bạn bằng VieNeu-TTS v3 Turbo.

Lệnh con:
  samples     Sinh 5 file nghe thử giọng mẫu có sẵn của VieNeu.
  enroll      Đăng ký (clone) giọng từ file thu của bạn, lưu để dùng lại.
  generate    Sinh audio bằng giọng đã enroll hoặc giọng mẫu có sẵn.
  blend       Trộn âm sắc giọng đã enroll với một giọng mẫu.
  list-voices Liệt kê giọng mẫu + giọng đã enroll.

Chạy bằng python của venv do scripts/setup.sh tạo:
  ~/.cache/vieneu-voice-clone/.venv/bin/python scripts/voice_clone.py --help

Model: VieNeu-TTS v3 Turbo (gói PyPI vieneu 3.8.7) của Phạm Nguyễn Ngọc Bảo,
giấy phép Apache 2.0. Tham số đã kiểm chứng: temperature=0.8, top_k=50.

CẢNH BÁO: chỉ clone giọng của chính bạn hoặc người đã đồng ý rõ ràng.
File voice.json sau khi enroll là "chìa khóa clone" giọng đó — giữ riêng tư,
không commit lên repo công khai, không chia sẻ. Ghi rõ là giọng AI khi phát hành.
"""
import argparse
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

CACHE_DIR = Path(os.environ.get(
    "VIENEU_VOICE_CLONE_HOME",
    Path.home() / ".cache" / "vieneu-voice-clone"))
os.environ.setdefault("HF_HOME", str(CACHE_DIR / "hf-cache"))
VOICES_DIR = CACHE_DIR / "voices"
TEMP, TOP_K, SR = 0.8, 50, 48000

# 5 giọng mẫu nghe thử: đa dạng vùng/giới/phong cách.
# Đây là giọng preset của VieNeu-TTS (Apache 2.0), không phải giọng người dùng.
SAMPLE_VOICES = [
    ("Thiện Minh", "thien-minh", "Bắc", "Nam", "kể chuyện"),
    ("Hải Đăng", "hai-dang", "Bắc", "Nam", "tự nhiên"),
    ("Trúc Ly", "truc-ly", "Bắc", "Nữ", "tự nhiên"),
    ("Thùy Dung", "thuy-dung", "Nam", "Nữ", "tin tức"),
    ("Quang Sơn", "quang-son", "Trung", "Nam", "tự nhiên"),
]
SAMPLE_TEXT = ("Chào bạn, đây là giọng mẫu của VieNeu. "
               "Bạn có thể nghe thử, rồi clone giọng của chính mình để làm pót-cát.")

# Phiên âm hoá từ tiếng Anh xen kẽ — không sửa thì model đọc lạ/sai
# (đã kiểm chứng thực tế). Thứ tự: cụm dài trước.
PHONETIC = [
    ("solo operators", "sô-lô ô-pơ-rây-tơ"),
    ("solo operator", "sô-lô ô-pơ-rây-tơ"),
    ("AI Agents", "ây-ai ây-giần"),
    ("AI Agent", "ây-ai ây-giần"),
    ("Deep Coach", "Đíp Cốt"),
    ("podcasts", "pót-cát"),
    ("podcast", "pót-cát"),
    ("AI", "ây-ai"),
]


def phoneticize(text):
    for src, dst in PHONETIC:
        text = re.sub(r"(?<!\w)" + re.escape(src) + r"(?!\w)", dst,
                      text, flags=re.IGNORECASE)
    return text


def load_tts():
    try:
        from vieneu import Vieneu
    except ImportError:
        sys.exit("LỖI: chưa cài gói vieneu. Chạy scripts/setup.sh trước, "
                 "rồi gọi voice_clone.py bằng python trong venv của skill "
                 f"({CACHE_DIR}/.venv/bin/python).")
    t0 = time.time()
    tts = Vieneu()
    print(f"load_s={time.time()-t0:.2f}", flush=True)
    return tts


def read_text(args):
    text = args.text if args.text else Path(args.text_file).read_text(encoding="utf-8")
    text = " ".join(text.split())
    if not getattr(args, "no_phonetic", False):
        text = phoneticize(text)
    return text


def save_audio(tts, audio, out):
    out = Path(out).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.suffix.lower() == ".wav":
        tts.save(audio, str(out))
    else:
        import numpy as np
        import soundfile as sf
        sf.write(str(out), np.asarray(audio, dtype=np.float32).reshape(-1), SR)
    import soundfile as sf
    info = sf.info(str(out))
    return out, info


def report(tag, out, info, gen_s):
    print(f"{tag}: gen_s={gen_s:.2f} duration_s={info.duration:.2f} "
          f"samplerate={info.samplerate} bytes={out.stat().st_size} "
          f"rtf={gen_s / info.duration:.3f} out={out}", flush=True)


# ---------- giọng đã enroll ----------

def slugify(name):
    slug = re.sub(r"[^0-9A-Za-zÀ-ỹ]+", "-", name.strip()).strip("-").lower()
    if not slug:
        sys.exit("LỖI: tên giọng không hợp lệ.")
    return slug


def enrolled_dir(name):
    return VOICES_DIR / slugify(name)


def load_enrolled(name):
    """Trả về dict giọng đã enroll, hoặc None nếu chưa có."""
    path = enrolled_dir(name) / "voice.json"
    if not path.exists():
        return None
    import numpy as np
    data = json.loads(path.read_text(encoding="utf-8"))
    entry = next(iter(data["presets"].values()))
    return {
        "description": entry.get("description", ""),
        "gender": entry.get("gender", ""),
        "style": entry.get("style", "tu_nhien"),
        "speaker_emb": np.asarray(entry["speaker_emb"], dtype=np.float32),
        "codes": (np.asarray(entry["codes"], dtype=np.int64)
                  if entry.get("codes") is not None else None),
    }


def resolve_voice(tts, name):
    """Ưu tiên giọng đã enroll; không có thì coi là tên giọng mẫu preset."""
    enrolled = load_enrolled(name)
    if enrolled is not None:
        return enrolled
    return name  # SDK tự tra preset theo tên, lỗi rõ nếu không tồn tại


# ---------- phân tích file thu ----------

def decode_audio(path):
    """Đọc file audio bất kỳ (wav/mp3/m4a/ogg...) -> (mono float32, sample_rate)."""
    import numpy as np
    import soundfile as sf
    path = Path(path).expanduser()
    if not path.exists():
        sys.exit(f"LỖI: không thấy file {path}")
    try:
        audio, sr = sf.read(str(path), always_2d=False)
    except Exception:
        # m4a/aac... soundfile không đọc được -> nhờ ffmpeg chuyển sang WAV
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
            tmp_path = tmp.name
        try:
            subprocess.run(
                ["ffmpeg", "-y", "-v", "error", "-i", str(path),
                 "-ac", "1", "-ar", str(SR), tmp_path],
                check=True)
        except (FileNotFoundError, subprocess.CalledProcessError):
            sys.exit(f"LỖI: không đọc được {path}. Hãy chuyển sang WAV/MP3, "
                     "hoặc cài ffmpeg để đọc m4a.")
        audio, sr = sf.read(tmp_path, always_2d=False)
        Path(tmp_path).unlink(missing_ok=True)
    audio = np.asarray(audio, dtype=np.float32)
    if audio.ndim > 1:
        audio = audio.mean(axis=1)
    return audio.reshape(-1), int(sr)


def analyze_and_pick_ref(audio, sr, target_s=6.0):
    """Phân tích lặng/clipping, chọn đoạn ref 5-8s sạch nhất.

    Trả về (ref_audio_48k, start_s, end_s, stats_dict).
    """
    import numpy as np
    duration = len(audio) / sr
    peak = float(np.max(np.abs(audio))) if len(audio) else 0.0
    peak_db = 20 * np.log10(peak) if peak > 0 else -999.0
    clip_ratio = float(np.mean(np.abs(audio) >= 0.999)) if len(audio) else 0.0

    frame = max(1, int(0.02 * sr))  # khung 20ms
    n_frames = len(audio) // frame
    if n_frames == 0:
        sys.exit("LỖI: file thu quá ngắn.")
    frames = audio[:n_frames * frame].reshape(n_frames, frame)
    rms = np.sqrt(np.mean(frames ** 2, axis=1))
    # Ngưỡng "có tiếng": -45 dBFS hoặc 8% đỉnh, lấy mức cao hơn
    thresh = max(10 ** (-45 / 20), peak * 0.08)
    speech = rms > thresh
    if not speech.any():
        sys.exit("LỖI: không nghe thấy tiếng nói trong file (quá nhỏ tiếng?).")
    first = int(np.argmax(speech)) * 0.02
    last = (n_frames - int(np.argmax(speech[::-1]))) * 0.02
    stats = {
        "duration_s": round(duration, 2),
        "peak_dbfs": round(float(peak_db), 1),
        "clip_ratio": round(clip_ratio, 5),
        "silence_head_s": round(float(first), 2),
        "silence_tail_s": round(float(duration - last), 2),
    }
    if duration < 5.0:
        sys.exit(f"LỖI: file thu chỉ {duration:.1f}s, cần tối thiểu 5s "
                 "(khuyên 15-60s để chọn đoạn sạch).")

    win_s = min(target_s, duration)
    win_frames = int(win_s / 0.02)
    step = 12  # trượt 0,24s
    best, best_score = 0, -1e18
    for start in range(0, max(1, n_frames - win_frames + 1), step):
        seg_speech = speech[start:start + win_frames]
        seg = frames[start:start + win_frames]
        seg_clip = float(np.mean(np.abs(seg) >= 0.999))
        # Điểm: tỉ lệ có tiếng cao, ít clipping, RMS vừa phải
        score = seg_speech.mean() * 2 - seg_clip * 20
        if score > best_score:
            best, best_score = start, score
    start_s = best * 0.02
    end_s = start_s + win_s
    ref = audio[int(start_s * sr):int(end_s * sr)].copy()

    # Chuẩn hoá đỉnh lên -1 dBFS nếu thu nhỏ tiếng (tối đa +24 dB)
    ref_peak = float(np.max(np.abs(ref))) or 1e-9
    gain = min(10 ** (-1 / 20) / ref_peak, 10 ** (24 / 20))
    if gain > 1.05:
        ref = ref * gain
        stats["normalize_gain_db"] = round(float(20 * np.log10(gain)), 1)
    # Fade nhẹ hai đầu tránh tiếng tách
    fade = min(int(0.01 * sr), len(ref) // 2)
    if fade > 0:
        ramp = np.linspace(0, 1, fade, dtype=np.float32)
        ref[:fade] *= ramp
        ref[-fade:] *= ramp[::-1]

    if sr != SR:  # resample tuyến tính đủ dùng cho ref; SDK tự denoise thêm
        x_old = np.linspace(0, 1, len(ref))
        x_new = np.linspace(0, 1, int(len(ref) * SR / sr))
        ref = np.interp(x_new, x_old, ref).astype(np.float32)
    return ref, round(float(start_s), 2), round(float(end_s), 2), stats


# ---------- lệnh con ----------

def cmd_samples(args):
    tts = load_tts()
    out_dir = Path(args.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    for name, slug, region, gender, style in SAMPLE_VOICES:
        t0 = time.time()
        audio = tts.infer(SAMPLE_TEXT, voice=name, temperature=TEMP, top_k=TOP_K)
        out, info = save_audio(tts, audio, out_dir / f"{slug}.mp3")
        report(f"sample {name} ({region}/{gender}/{style})",
               out, info, time.time() - t0)


def cmd_enroll(args):
    import numpy as np
    import soundfile as sf
    from importlib.metadata import version

    audio, sr = decode_audio(args.audio)
    ref, start_s, end_s, stats = analyze_and_pick_ref(audio, sr)
    print(f"audio_stats={json.dumps(stats, ensure_ascii=False)}")
    print(f"ref_segment={start_s:.2f}-{end_s:.2f}s ({end_s-start_s:.2f}s)")
    if stats["clip_ratio"] > 0.001:
        print("CẢNH BÁO: file thu có clipping (đọc quá to/gần). "
              "Nên thu lại nhỏ tiếng hơn, điện thoại cách miệng 15-20cm.")

    vdir = enrolled_dir(args.name)
    vdir.mkdir(parents=True, exist_ok=True)
    vdir.chmod(stat.S_IRWXU)
    ref_path = vdir / "ref.wav"
    sf.write(str(ref_path), ref, SR, subtype="PCM_16")
    ref_path.chmod(stat.S_IRUSR | stat.S_IWUSR)

    tts = load_tts()
    t0 = time.time()
    tts.add_voice(args.name, str(ref_path), denoise=True,
                  description=f"Giọng clone của {args.name} (enroll bằng vieneu-voice-clone)",
                  gender=args.gender or "", save=False)
    entry = tts.get_preset_voice(args.name)
    print(f"enroll_s={time.time()-t0:.2f}")
    emb, codes = entry.get("speaker_emb"), entry.get("codes")
    data = {
        "meta": {
            "note": "Giọng clone enroll bằng skill vieneu-voice-clone; "
                    "speaker embedding + reference codes, định dạng như "
                    "voices_v3_turbo.json của SDK vieneu",
            "sdk_version": version("vieneu"),
            "ref_segment_s": [start_s, end_s],
            "audio_stats": stats,
            "consent": "Chỉ dùng khi đây là giọng của chính người enroll "
                       "hoặc người đã đồng ý rõ ràng",
        },
        "default_voice": args.name,
        "presets": {args.name: {
            "description": entry.get("description", ""),
            "gender": entry.get("gender", ""),
            "style": entry.get("style", "tu_nhien"),
            "speaker_emb": [round(float(x), 6)
                            for x in np.asarray(emb).reshape(-1)]
                           if emb is not None else None,
            "codes": np.asarray(codes, dtype=int).tolist()
                     if codes is not None else None,
        }},
    }
    voice_json = vdir / "voice.json"
    voice_json.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    voice_json.chmod(stat.S_IRUSR | stat.S_IWUSR)
    print(f"enrolled name={args.name!r} dir={vdir}")
    print("LƯU Ý: voice.json là chìa khóa clone giọng này — giữ riêng tư, "
          "không commit lên repo công khai, không chia sẻ.")
    print(f'Sinh thử: voice_clone.py generate --voice "{args.name}" '
          f'--text "Xin chào, đây là giọng của tôi." --output thu.wav')


def cmd_generate(args):
    tts = load_tts()
    voice = resolve_voice(tts, args.voice)
    text = read_text(args)
    t0 = time.time()
    audio = tts.infer(text, voice=voice, temperature=TEMP, top_k=TOP_K)
    out, info = save_audio(tts, audio, args.output)
    report(f"generate voice={args.voice}", out, info, time.time() - t0)


def cmd_blend(args):
    import numpy as np
    if not 0.0 <= args.ratio <= 1.0:
        sys.exit("LỖI: --ratio phải trong khoảng 0..1 "
                 "(tỉ lệ giọng đã enroll trong bản trộn).")
    enrolled = load_enrolled(args.voice)
    if enrolled is None:
        sys.exit(f"LỖI: chưa enroll giọng {args.voice!r}. "
                 "Chạy lệnh enroll trước.")
    tts = load_tts()
    preset = tts.get_preset_voice(args.with_voice)
    preset_emb = np.asarray(preset["speaker_emb"], dtype=np.float32)
    mixed = args.ratio * enrolled["speaker_emb"] + (1 - args.ratio) * preset_emb
    mixed = mixed * (np.linalg.norm(enrolled["speaker_emb"]) / np.linalg.norm(mixed))
    voice = dict(enrolled)
    voice["speaker_emb"] = mixed.astype(np.float32)
    # reference codes giữ của giọng đã enroll
    text = read_text(args)
    t0 = time.time()
    audio = tts.infer(text, voice=voice, temperature=TEMP, top_k=TOP_K)
    out, info = save_audio(tts, audio, args.output)
    report(f"blend {args.voice} x {args.with_voice} ratio={args.ratio}",
           out, info, time.time() - t0)


def cmd_list_voices(args):
    print("Giọng mẫu nghe thử (preset VieNeu, xem thư mục samples/):")
    for name, slug, region, gender, style in SAMPLE_VOICES:
        print(f"  - {name} — {region} · {gender} · {style}  (samples/{slug}.mp3)")
    print("\nGiọng đã enroll trên máy này:")
    found = False
    if VOICES_DIR.exists():
        for vdir in sorted(VOICES_DIR.iterdir()):
            if (vdir / "voice.json").exists():
                print(f"  - {vdir.name}  ({vdir})")
                found = True
    if not found:
        print("  (chưa có — dùng lệnh enroll để clone giọng của bạn)")
    if args.all:
        tts = load_tts()
        print("\nToàn bộ giọng preset của SDK:")
        for label, voice_id in tts.list_preset_voices():
            print(f"  - {label}  [{voice_id}]")


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("samples", help="Sinh 5 file nghe thử giọng mẫu")
    p.add_argument("--out-dir", default="samples",
                   help="Thư mục chứa file mẫu (mặc định: samples)")
    p.set_defaults(func=cmd_samples)

    p = sub.add_parser("enroll", help="Clone giọng từ file thu của bạn")
    p.add_argument("--audio", required=True, help="File thu giọng (wav/mp3/m4a...)")
    p.add_argument("--name", required=True, help="Tên giọng, ví dụ: giong-cua-toi")
    p.add_argument("--gender", default="", help="Giới tính (tuỳ chọn, ghi vào meta)")
    p.set_defaults(func=cmd_enroll)

    for cmd, help_text in [("generate", "Sinh audio bằng giọng đã enroll/giọng mẫu"),
                           ("blend", "Trộn âm sắc giọng đã enroll với giọng mẫu")]:
        p = sub.add_parser(cmd, help=help_text)
        p.add_argument("--voice", required=True,
                       help="Tên giọng đã enroll" +
                            (" hoặc tên giọng mẫu" if cmd == "generate" else ""))
        if cmd == "blend":
            p.add_argument("--with", dest="with_voice", required=True,
                           help="Tên giọng mẫu để trộn, ví dụ: Thiện Minh")
            p.add_argument("--ratio", type=float, default=0.5,
                           help="Tỉ lệ giọng đã enroll, 0..1 (mặc định 0.5)")
        src = p.add_mutually_exclusive_group(required=True)
        src.add_argument("--text", help="Văn bản cần đọc")
        src.add_argument("--text-file", help="File chứa văn bản cần đọc")
        p.add_argument("--output", required=True, help="File đầu ra (.wav/.mp3)")
        p.add_argument("--no-phonetic", action="store_true",
                       help="Không phiên âm hoá từ tiếng Anh")
        p.set_defaults(func=cmd_generate if cmd == "generate" else cmd_blend)

    p = sub.add_parser("list-voices", help="Liệt kê giọng mẫu + giọng đã enroll")
    p.add_argument("--all", action="store_true",
                   help="Liệt kê toàn bộ 25 giọng preset của SDK (nạp model)")
    p.set_defaults(func=cmd_list_voices)

    args = ap.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
