#!/usr/bin/env bash
# Cài môi trường cho skill vieneu-voice-clone.
# Tạo venv + cache model + thư mục giọng đã enroll ngoài thư mục skill
# (mặc định ~/.cache/vieneu-voice-clone) để repo skill luôn sạch và
# giọng clone của bạn không bao giờ lẫn vào thư mục có thể commit.
# Chạy lại nhiều lần không hỏng: venv đã có thì dùng lại,
# pip chỉ cài lại khi thiếu/sai phiên bản.
set -euo pipefail

CACHE_DIR="${VIENEU_VOICE_CLONE_HOME:-$HOME/.cache/vieneu-voice-clone}"
VENV="$CACHE_DIR/.venv"
mkdir -p "$CACHE_DIR/hf-cache" "$CACHE_DIR/voices"
chmod 700 "$CACHE_DIR/voices" 2>/dev/null || true

if ! command -v python3 >/dev/null 2>&1; then
  echo "LỖI: không tìm thấy python3. Cần Python 3.10 trở lên." >&2
  exit 1
fi
python3 - <<'EOF' || { echo "LỖI: cần Python 3.10 trở lên." >&2; exit 1; }
import sys
sys.exit(0 if sys.version_info >= (3, 10) else 1)
EOF

if [ ! -x "$VENV/bin/python" ]; then
  echo "Tạo venv tại $VENV ..."
  python3 -m venv "$VENV"
fi

"$VENV/bin/python" -m pip install --upgrade pip --quiet
echo "Cài vieneu==3.8.7 (CPU/ONNX, không cần GPU) ..."
"$VENV/bin/python" -m pip install "vieneu==3.8.7"

SKILL_DIR="$(cd "$(dirname "$0")/.." && pwd)"
echo
echo "Xong. Các lệnh chính:"
echo "  $VENV/bin/python \"$SKILL_DIR/scripts/voice_clone.py\" list-voices"
echo "  $VENV/bin/python \"$SKILL_DIR/scripts/voice_clone.py\" enroll --audio giong-cua-ban.m4a --name giong-cua-toi"
echo "  $VENV/bin/python \"$SKILL_DIR/scripts/voice_clone.py\" generate --voice giong-cua-toi --text \"Xin chào\" --output out.wav"
echo "Lần chạy đầu tiên sẽ tải model VieNeu-TTS v3 Turbo từ Hugging Face"
echo "vào $CACHE_DIR/hf-cache (tổng dung lượng venv + model khoảng 1,5 GB)."
