#!/bin/bash
# Downloads and converts models. Called by build.sh, or run standalone to refresh models.
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV_PYTHON="$SCRIPT_DIR/venv/bin/python3"
VENV_CT2="$SCRIPT_DIR/venv/bin/ct2-transformers-converter"
MODELS_DIR="$SCRIPT_DIR/models"

if [ ! -f "$VENV_PYTHON" ]; then
  echo "Error: venv not found. Run ./build.sh first."
  exit 1
fi

# ── Translation models ─────────────────────────────────────────────────────
echo "=== Converting OPUS-MT models to CTranslate2 format ==="

convert_opus_mt() {
  local model="$1"
  local out_dir="$2"
  "$VENV_CT2" --model "$model" --output_dir "$out_dir" --quantization int8 --force
  # ct2-transformers-converter does not copy SPM tokenizer files; pull from HF cache
  local cache_dir
  cache_dir=$("$VENV_PYTHON" -c "
from huggingface_hub import snapshot_download
print(snapshot_download('$model', local_files_only=True))
" 2>/dev/null || true)
  if [ -n "$cache_dir" ]; then
    cp "$cache_dir/source.spm" "$out_dir/" 2>/dev/null || true
    cp "$cache_dir/target.spm" "$out_dir/" 2>/dev/null || true
  fi
}

echo "Helsinki-NLP/opus-mt-en-es ..."
convert_opus_mt Helsinki-NLP/opus-mt-en-es "$MODELS_DIR/ct2-opus-mt-en-es"

echo "Helsinki-NLP/opus-mt-es-en ..."
convert_opus_mt Helsinki-NLP/opus-mt-es-en "$MODELS_DIR/ct2-opus-mt-es-en"

# ── Vosk Spanish model ─────────────────────────────────────────────────────
echo ""
echo "=== Downloading Vosk Spanish model ==="

VOSK_MODEL="vosk-model-small-es-0.42"
VOSK_ZIP="$MODELS_DIR/$VOSK_MODEL.zip"

if [ -d "$MODELS_DIR/$VOSK_MODEL" ]; then
  echo "Already exists, skipping."
else
  echo "Downloading $VOSK_MODEL (~40MB) ..."
  wget -q --show-progress -O "$VOSK_ZIP" \
    "https://alphacephei.com/vosk/models/$VOSK_MODEL.zip"
  unzip -q -d "$MODELS_DIR" "$VOSK_ZIP"
  rm "$VOSK_ZIP"
  echo "Saved to $MODELS_DIR/$VOSK_MODEL"
fi

echo ""
echo "=== Downloading Whisper English model ==="

WHISPER_MODEL="ggml-base.en.bin"
WHISPER_MODEL_NAME="base.en"

if [ -d "$MODELS_DIR/$WHISPER_MODEL" ]; then
  echo "Already exists, skipping"
else
  echo "Downloading $WHISPER_MODEL (~200MB) ..."
  bash ./whisper.cpp/models/download-ggml-model.sh "$WHISPER_MODEL_NAME" && mv ./whisper.cpp/models/"$WHISPER_MODEL" "$MODELS_DIR"
  echo "Saved to $MODELS_DIR $WHISPER_MODEL"
fi

echo ""
echo "=== Models ready ==="
