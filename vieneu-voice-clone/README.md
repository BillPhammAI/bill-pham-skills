# vieneu-voice-clone

Clone giọng tiếng Việt của **chính bạn** từ một file thu 15-60 giây,
rồi sinh podcast / voice-over bằng giọng đó — chạy hoàn toàn trên máy
của bạn, không cần GPU, không gửi giọng lên dịch vụ nào.

Skill by Coach Bill Pham, dựa trên model mã nguồn mở
**VieNeu-TTS v3 Turbo** của **Phạm Nguyễn Ngọc Bảo** (Apache 2.0):
https://github.com/pnnbao97/VieNeu-TTS

Skill này không chứa giọng của bất kỳ cá nhân nào. Có 5 giọng mẫu
preset của VieNeu để nghe thử — chạy lệnh `samples` để sinh file MP3
nghe thử tại chỗ (repo không kèm file MP3).

## Cài đặt

```bash
git clone <repo-nay> ~/workspace/custom-skills/vieneu-voice-clone
cd ~/workspace/custom-skills/vieneu-voice-clone
bash scripts/setup.sh
```

Yêu cầu: Python 3.10+, khoảng 1,5 GB ổ đĩa trống, RAM trống ~2 GB.
Không cần card đồ họa. Lần chạy đầu tiên tải model từ Hugging Face,
sau đó chạy offline. File thu dạng m4a cần thêm `ffmpeg` trên máy.

## Dùng nhanh

```bash
PY=~/.cache/vieneu-voice-clone/.venv/bin/python

# Nghe thử / liệt kê giọng mẫu (sinh 5 file MP3 mẫu tại chỗ)
$PY scripts/voice_clone.py list-voices
$PY scripts/voice_clone.py samples --out-dir samples
ls samples/

# Clone giọng của bạn (thu mẫu theo hướng dẫn trong SKILL.md)
$PY scripts/voice_clone.py enroll --audio giong-cua-ban.m4a --name giong-cua-toi

# Sinh audio bằng giọng đã clone
$PY scripts/voice_clone.py generate --voice giong-cua-toi \
  --text "Chào mừng bạn đến với podcast của tôi." --output tap-1.wav

# Hoặc sinh bằng giọng mẫu có sẵn
$PY scripts/voice_clone.py generate --voice "Thiện Minh" \
  --text "Xin chào các bạn." --output mau.wav

# Trộn âm sắc giọng clone với giọng mẫu (50/50)
$PY scripts/voice_clone.py blend --voice giong-cua-toi --with "Thiện Minh" \
  --ratio 0.5 --text "Xin chào các bạn." --output tron.wav
```

Từ tiếng Anh xen kẽ (podcast, AI, solo operator...) được tự phiên âm hoá
để model đọc đúng; tắt bằng `--no-phonetic`.

## Giọng mẫu

Chạy lệnh `samples` ở trên để sinh các file MP3 này vào `samples/`:

| File | Giọng | Vùng | Giới | Phong cách |
|---|---|---|---|---|
| `samples/thien-minh.mp3` | Thiện Minh | Bắc | Nam | kể chuyện |
| `samples/hai-dang.mp3` | Hải Đăng | Bắc | Nam | tự nhiên |
| `samples/truc-ly.mp3` | Trúc Ly | Bắc | Nữ | tự nhiên |
| `samples/thuy-dung.mp3` | Thùy Dung | Nam | Nữ | tin tức |
| `samples/quang-son.mp3` | Quang Sơn | Trung | Nam | tự nhiên |

SDK VieNeu còn tổng cộng 25 giọng preset: `list-voices --all`.

## An ninh giọng — đọc kỹ

- Chỉ clone giọng của chính bạn hoặc người đã đồng ý rõ ràng.
  Không dùng để giả mạo hay lừa đảo.
- Giọng đã enroll lưu tại `~/.cache/vieneu-voice-clone/voices/`.
  File `voice.json` trong đó là chìa khóa clone giọng: giữ riêng tư,
  không commit lên GitHub công khai, không chia sẻ.
- Ghi rõ là giọng AI khi phát hành audio.

Chi tiết quy trình thu mẫu, kịch bản đọc mẫu và cách xử lý khi clone
chưa giống: xem `SKILL.md`.
