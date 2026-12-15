#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
WITH_ML=0
INSTALL_REMOTION=0

for arg in "$@"; do
  case "$arg" in
    --with-ml) WITH_ML=1 ;;
    --with-remotion) INSTALL_REMOTION=1 ;;
    --all) WITH_ML=1; INSTALL_REMOTION=1 ;;
    *)
      echo "Unknown option: $arg"
      echo "Usage: bash scripts/setup.sh [--with-ml] [--with-remotion] [--all]"
      exit 1
      ;;
  esac
done

echo "==> Checking system dependencies..."
export PATH="$HOME/.gemini/antigravity/bin:/opt/homebrew/bin:/usr/local/bin:$PATH"

missing=()
for bin in python3 ffmpeg ffprobe node npm; do
  if ! command -v "$bin" >/dev/null 2>&1; then
    missing+=("$bin")
  else
    echo "  [OK] $bin -> $(command -v "$bin")"
  fi
done

if [ ${#missing[@]} -gt 0 ]; then
  echo "Missing system tools: ${missing[*]}"
  if command -v brew >/dev/null 2>&1; then
    echo "Installing missing Homebrew packages where available..."
    for m in "${missing[@]}"; do
      case "$m" in
        ffmpeg|ffprobe) brew install ffmpeg || true ;;
        node|npm) brew install node || true ;;
        python3) brew install python || true ;;
      esac
    done
  else
    echo "Install missing tools manually (ffmpeg, node, python3) and re-run."
    exit 1
  fi
fi

if command -v swift >/dev/null 2>&1; then
  echo "  [OK] swift -> $(command -v swift) (macOS Vision OCR available)"
else
  echo "  [INFO] swift not found (macOS Vision OCR optional)"
fi

echo "==> Setting up Python virtual environment (.venv)..."
if [ ! -d "$ROOT_DIR/.venv" ]; then
  python3 -m venv "$ROOT_DIR/.venv"
fi
"$ROOT_DIR/.venv/bin/pip" install --upgrade pip >/dev/null
"$ROOT_DIR/.venv/bin/pip" install -r "$ROOT_DIR/requirements.txt"

if [ "$WITH_ML" -eq 1 ]; then
  echo "==> Installing optional ML voice & transcription dependencies..."
  "$ROOT_DIR/.venv/bin/pip" install -r "$ROOT_DIR/requirements-ml.txt"
fi

if [ "$INSTALL_REMOTION" -eq 1 ]; then
  echo "==> Installing Remotion starter npm dependencies..."
  (cd "$ROOT_DIR/templates/remotion-starter" && npm install)
fi

echo "==> Running unit tests..."
"$ROOT_DIR/.venv/bin/python" -m unittest discover -s "$ROOT_DIR/tests" -v

echo "==> Setup complete! Activate with: source .venv/bin/activate"
