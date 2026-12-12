---
name: vieneu-voice-clone
description: Clone giọng tiếng Việt của chính người dùng từ file thu 15-60 giây bằng VieNeu-TTS v3 Turbo (chạy CPU trên máy, không cần GPU), sinh podcast/voice-over bằng giọng đã clone, nghe thử 5 giọng mẫu có sẵn, và trộn âm sắc giọng clone với giọng mẫu. Dùng khi người dùng muốn tạo giọng đọc AI từ giọng của chính họ, làm podcast bằng giọng clone, hoặc nghe thử giọng mẫu tiếng Việt Bắc/Trung/Nam.
---

# VieNeu Voice Clone — clone giọng của chính bạn

Skill by Coach Bill Pham. Model: **VieNeu-TTS v3 Turbo** của
**Phạm Nguyễn Ngọc Bảo**, giấy phép **Apache 2.0**
(repo gốc: github.com/pnnbao97/VieNeu-TTS). Giọng mẫu là giọng preset
của VieNeu-TTS, phân phối theo cùng giấy phép Apache 2.0.

Skill này **không chứa giọng của bất kỳ cá nhân nào**. Giọng clone được tạo
từ file thu của chính người dùng, trên máy của người dùng, và lưu ngoài
thư mục skill.

## Cài đặt

```bash
bash scripts/setup.sh
```

Tạo venv + cache model tại `~/.cache/vieneu-voice-clone`
(đổi bằng biến môi trường `VIENEU_VOICE_CLONE_HOME`), cài `vieneu==3.8.7`.
Cần Python 3.10+, khoảng 1,5 GB ổ đĩa, RAM trống ~2 GB. Không cần GPU.
Lần chạy đầu tải model từ Hugging Face; sau đó chạy offline.

Mọi lệnh dưới đây gọi bằng python của venv:

```bash
PY=~/.cache/vieneu-voice-clone/.venv/bin/python
$PY scripts/voice_clone.py list-voices
```

## Nghe thử giọng mẫu

Có 5 giọng mẫu cùng một câu, đa dạng vùng/giới:
Thiện Minh (Bắc, nam, kể chuyện), Hải Đăng (Bắc, nam, tự nhiên),
Trúc Ly (Bắc, nữ, tự nhiên), Thùy Dung (Nam, nữ, tin tức),
Quang Sơn (Trung, nam, tự nhiên). File MP3 nghe thử không kèm trong repo —
chạy lệnh `samples` để sinh 5 giọng mẫu tại chỗ vào thư mục `samples/`.
Sinh audio trực tiếp bằng giọng mẫu: `generate --voice "Thiện Minh" ...`
SDK còn 25 giọng preset — xem hết bằng `list-voices --all`.

## Quy trình clone giọng của người dùng

### 1. Thu mẫu

Kịch bản đề xuất (45-60 giây; tối thiểu 15 giây vẫn enroll được nhưng
đoạn sạch để chọn ít hơn). Cố ý có từ tiếng Anh để model bám cách đọc
của chính người dùng:

> Chào mừng bạn đến với podcast của tôi. Tôi là [tên của bạn], một
> Deep Coach và chuyên gia chiến lược AI. Hơn mười năm qua, tôi học được
> một điều: mỗi người đều có một miền xuất sắc của riêng mình. Khi bạn
> tìm thấy miền đó, và biết dùng trí tuệ nhân tạo đúng cách, công việc
> không còn là gánh nặng. Nó trở thành nơi bạn sống trọn vẹn nhất.
> Trong chương trình này, chúng ta sẽ nói về AI Agent, về solo operator,
> và về cách xây dựng một doanh nghiệp tự hành, bắt đầu từ chính con
> người bạn. Cảm ơn bạn đã lắng nghe. Hẹn gặp lại bạn trong tập tiếp theo.

Cách thu để mẫu sạch:

- Phòng yên, tắt quạt/máy lạnh nếu được.
- Điện thoại cách miệng **15-20 cm**, hơi lệch sang bên tránh tiếng bật hơi.
- Đọc vừa phải, **đừng đọc to** — đỉnh chạm ngưỡng (clipping) làm giọng gắt
  và clone kém giống. Đọc như nói chuyện với một người ngồi đối diện.
- Ngắt nghỉ tự nhiên ở dấu chấm, không đọc một mạch.

### 2. Enroll

```bash
$PY scripts/voice_clone.py enroll --audio giong-cua-ban.m4a --name giong-cua-toi
```

Script phân tích file (khoảng lặng đầu/cuối, clipping, độ lớn), tự chọn
đoạn tham chiếu 5-8 giây sạch nhất, chuẩn hoá âm lượng, enroll và lưu
`voice.json` vào `~/.cache/vieneu-voice-clone/voices/giong-cua-toi/`
(thư mục quyền 700, file 600). Nhận file wav/mp3/m4a/ogg
(m4a cần ffmpeg trên máy).

### 3. Sinh thử và phán quyết

```bash
$PY scripts/voice_clone.py generate --voice giong-cua-toi \
  --text "Chào mừng bạn đến với podcast của tôi." --output thu.wav
```

Nghe và chấm: độ giống, nhịp, phát âm. Chưa đạt thì thu mẫu lại sạch hơn
hoặc enroll lại — đừng cố chỉnh bằng tham số. Đạt rồi thì giọng đã lưu
dùng lại mãi, không enroll lại.

### 4. Trộn âm sắc (tuỳ chọn)

```bash
$PY scripts/voice_clone.py blend --voice giong-cua-toi --with "Thiện Minh" \
  --ratio 0.5 --text "..." --output tron.wav
```

Trộn speaker embedding giọng clone với giọng mẫu (`--ratio` là tỉ lệ
giọng clone, 0.5 = 50/50), giữ reference codes của giọng clone.
Hữu ích khi muốn giọng mềm/mượt hơn mà vẫn mang âm sắc của mình.

## Phiên âm hoá từ tiếng Anh

Model đọc lạ/sai từ tiếng Anh xen kẽ nếu để nguyên. Script tự thay thế
(tắt bằng `--no-phonetic`):

| Gốc | Đọc thành |
|---|---|
| podcast | pót-cát |
| solo operator | sô-lô ô-pơ-rây-tơ |
| AI Agent | ây-ai ây-giần |
| Deep Coach | Đíp Cốt |
| AI | ây-ai |

Tên riêng tiếng Anh khác: tự phiên âm theo cách bạn muốn nghe trước khi
đưa vào `--text`. Chia câu ngắn, ngắt nghỉ ở dấu chấm.

## Thông số đã kiểm chứng

- temperature=0.8, top_k=50 (mặc định của script).
- Tốc độ sinh trên CPU thường: RTF khoảng 1,4-1,7 — sinh chậm hơn thời
  gian thực, podcast dài nên sinh theo lô trước giờ đăng.
- Nạp model mỗi lần chạy mất khoảng 10-15 giây.

## An ninh và đồng ý — bắt buộc

- **Chỉ clone giọng của chính bạn**, hoặc giọng người đã đồng ý rõ ràng
  cho việc clone. Không clone giọng người khác để giả mạo, lừa đảo,
  hay tạo nội dung gây hiểu nhầm.
- File `voice.json` sau enroll là **chìa khóa clone** giọng đó: ai có file
  đều sinh được giọng giống. Giữ riêng tư, **không commit lên repo công
  khai, không chia sẻ**. Skill đã để giọng enroll ngoài thư mục skill và
  chặn trong `.gitignore` — đừng phá vỡ điều đó.
- Khi phát hành audio giọng clone, **ghi rõ là giọng AI**.
