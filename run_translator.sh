#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WHISPER_BIN="$SCRIPT_DIR/whisper.cpp/build/bin/whisper-stream"
MODELS_DIR="$SCRIPT_DIR/models"
VENV_PYTHON="$SCRIPT_DIR/venv/bin/python3"
BRIDGE_SCRIPT="$SCRIPT_DIR/translate_bridge.py"
VOSK_SCRIPT="$SCRIPT_DIR/vosk_stream.py"
SETTINGS="$SCRIPT_DIR/settings.toml"

# Read a value from settings.toml: cfg section.key
cfg() {
    /usr/bin/python3 - "$1" "$SETTINGS" <<'EOF'
import sys, tomllib
section, key = sys.argv[1].split(".")
with open(sys.argv[2], "rb") as f:
    print(tomllib.load(f)[section][key])
EOF
}

echo "==========================================="
echo "   Real-Time Offline Translator (CLI)      "
echo "==========================================="
echo ""

echo "Select translation direction:"
echo "1) English -> Spanish"
echo "2) Spanish -> English"
read -p "Choice [1]: " lang_choice
lang_choice=${lang_choice:-1}

if [ "$lang_choice" -eq "1" ]; then
    SOURCE_LANG="en"
else
    SOURCE_LANG="es"
fi

echo ""
echo "Audio note: whisper-stream / Vosk use your default microphone."
echo "Use pavucontrol or helvum to reroute audio if needed."
echo ""
read -p "Press Enter to start..."

echo ""
echo "--- Starting Pipeline ---"
echo "Source: $SOURCE_LANG"

if [ "$SOURCE_LANG" = "en" ]; then
    WHISPER_MODEL=$(cfg whisper.model)
    WHISPER_THREADS=$(cfg whisper.threads)
    WHISPER_STEP=$(cfg whisper.step_ms)
    WHISPER_LENGTH=$(cfg whisper.length_ms)
    MODEL_PATH="$MODELS_DIR/ggml-${WHISPER_MODEL}.bin"

    echo "Whisper model: $WHISPER_MODEL  threads: $WHISPER_THREADS  step: ${WHISPER_STEP}ms  length: ${WHISPER_LENGTH}ms"
    echo ""

    "$WHISPER_BIN" -m "$MODEL_PATH" -l en \
        -t "$WHISPER_THREADS" \
        --step "$WHISPER_STEP" \
        --length "$WHISPER_LENGTH" | \
        "$VENV_PYTHON" "$BRIDGE_SCRIPT" --source-lang en
else
    VOSK_MODEL=$(cfg vosk.model)
    echo "Vosk model: $VOSK_MODEL"
    echo ""

    "$VENV_PYTHON" "$VOSK_SCRIPT" | \
        "$VENV_PYTHON" "$BRIDGE_SCRIPT" --source-lang es
fi
