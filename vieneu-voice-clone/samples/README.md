# Giọng mẫu nghe thử

Repo không kèm file MP3. Chạy lệnh `samples` ở cuối trang này để sinh
5 file MP3 nghe thử tại chỗ, cùng một câu: *"Chào bạn, đây là giọng mẫu
của VieNeu. Bạn có thể nghe thử, rồi clone giọng của chính mình để làm
pót-cát."*

| File | Giọng | Vùng | Giới | Phong cách |
|---|---|---|---|---|
| `thien-minh.mp3` | Thiện Minh | Bắc | Nam | kể chuyện |
| `hai-dang.mp3` | Hải Đăng | Bắc | Nam | tự nhiên |
| `truc-ly.mp3` | Trúc Ly | Bắc | Nữ | tự nhiên |
| `thuy-dung.mp3` | Thùy Dung | Nam | Nữ | tin tức |
| `quang-son.mp3` | Quang Sơn | Trung | Nam | tự nhiên |

Nguồn: giọng preset của **VieNeu-TTS** (Phạm Nguyễn Ngọc Bảo),
phân phối theo giấy phép **Apache 2.0** cùng model.
Sinh lại các file này bằng:

```bash
~/.cache/vieneu-voice-clone/.venv/bin/python scripts/voice_clone.py samples --out-dir samples
```
