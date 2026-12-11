#!/bin/sh
# One-time setup on a fresh machine: Python packages + the free Piper voice (Ryan, en_US).
set -e
cd "$(dirname "$0")/.."
pip install --break-system-packages -q cairocffi numpy piper-tts
mkdir -p voices
for f in en_US-ryan-high.onnx en_US-ryan-high.onnx.json; do
  [ -s "voices/$f" ] || curl -sSL -o "voices/$f" "https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/ryan/high/$f"
done
fc-list | grep -qi "Inter" || echo "WARNING: Inter font not found; text will use a fallback font."
echo "setup ok"
