#!/bin/bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WHISPER_DIR="$SCRIPT_DIR/whisper.cpp"
BUILD_DIR="$WHISPER_DIR/build"

echo "=============================================="
echo "  Real-Time Offline Translator — Build Setup  "
echo "=============================================="
echo ""

# ── 1. Detect package manager ──────────────────────────────────────────────
if command -v apt-get &>/dev/null; then
    PKG_MANAGER="apt"
elif command -v dnf &>/dev/null; then
    PKG_MANAGER="dnf"
elif command -v pacman &>/dev/null; then
    PKG_MANAGER="pacman"
else
    PKG_MANAGER="unknown"
    echo "Warning: could not detect apt/dnf/pacman."
    echo "Install C++ build tools, cmake, SDL2, and python3 manually."
    echo ""
fi

# ── 2. GPU backend ─────────────────────────────────────────────────────────
echo "Select whisper.cpp compute backend:"
echo "  1) CPU only  — works on any machine, no GPU required"
echo "  2) CUDA      — NVIDIA GPUs (CUDA Toolkit must be pre-installed)"
echo "  3) Vulkan    — AMD / NVIDIA / Intel (cross-vendor GPU via Vulkan)"
echo "  4) Metal     — macOS only, not available on Linux"
echo ""
read -p "Choice [1]: " backend_choice
backend_choice=${backend_choice:-1}

case "$backend_choice" in
    2) BACKEND="cuda"   ;;
    3) BACKEND="vulkan" ;;
    4) echo "Error: Metal is macOS only and cannot be built on Linux."; exit 1 ;;
    *) BACKEND="cpu"    ;;
esac

echo ""
echo "Backend selected: $BACKEND"
echo ""

# ── 3. System dependencies ─────────────────────────────────────────────────
echo "=== Installing system dependencies ==="

install_apt() {
    sudo apt-get update -q
    sudo apt-get install -y build-essential cmake git python3 python3-pip python3-venv libsdl2-dev wget unzip
    if [ "$BACKEND" = "vulkan" ]; then sudo apt-get install -y libvulkan-dev glslang-tools; fi
}
install_dnf() {
    sudo dnf install -y gcc-c++ cmake make git python3 python3-pip SDL2-devel wget unzip
    if [ "$BACKEND" = "vulkan" ]; then sudo dnf install -y vulkan-devel glslang; fi
}
install_pacman() {
    sudo pacman -Sy --noconfirm base-devel cmake git python python-pip sdl2 wget unzip
    if [ "$BACKEND" = "vulkan" ]; then sudo pacman -S --noconfirm vulkan-devel glslang; fi
}

case "$PKG_MANAGER" in
    apt)    install_apt    ;;
    dnf)    install_dnf    ;;
    pacman) install_pacman ;;
    *)
        echo "Manual install required:"
        echo "  apt:    build-essential cmake git python3 python3-venv libsdl2-dev wget unzip"
        echo "  dnf:    gcc-c++ cmake make git python3 python3-pip SDL2-devel wget unzip"
        echo "  pacman: base-devel cmake git python python-pip sdl2 wget unzip"
        [ "$BACKEND" = "vulkan" ] && echo "  Vulkan: libvulkan-dev + glslang-tools / vulkan-devel + glslang / vulkan-devel + glslang"
        echo ""
        read -p "Continue anyway? [y/N]: " cont
        [[ "$cont" =~ ^[Yy]$ ]] || exit 1
        ;;
esac

if [ "$BACKEND" = "cuda" ]; then
    echo ""
    echo "CUDA note: the NVIDIA CUDA Toolkit must already be installed."
    echo "  https://developer.nvidia.com/cuda-downloads"
    echo "cmake will abort with a clear error if it is not found."
    echo ""
fi

# ── 4. Python virtual environment ──────────────────────────────────────────
echo ""
echo "=== Setting up Python virtual environment ==="

# tomllib (used by this project) requires Python 3.11+
PYVER=$(python3 -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")
PYOK=$(python3  -c "import sys; print('ok' if sys.version_info >= (3,11) else 'fail')")
if [ "$PYOK" != "ok" ]; then
    echo "Error: Python 3.11+ required, found $PYVER."
    exit 1
fi
echo "Python $PYVER — OK"

echo "Creating venv..."
python3 -m venv "$SCRIPT_DIR/venv"

echo "Installing Python packages (this may take a minute)..."
"$SCRIPT_DIR/venv/bin/pip" install --upgrade pip -q
# torch (CPU-only wheel, ~200 MB) is required by ct2-transformers-converter at conversion time
"$SCRIPT_DIR/venv/bin/pip" install torch --index-url https://download.pytorch.org/whl/cpu -q
"$SCRIPT_DIR/venv/bin/pip" install \
    ctranslate2      \
    sentencepiece    \
    vosk             \
    sounddevice      \
    transformers     \
    huggingface_hub  \
    -q

echo "Python environment ready."

# ── 5. Build whisper.cpp ───────────────────────────────────────────────────
echo ""
echo "=== Building whisper.cpp ($BACKEND) ==="

if [ ! -f "$WHISPER_DIR/CMakeLists.txt" ]; then
    echo "Initializing whisper.cpp submodule ..."
    git -C "$SCRIPT_DIR" submodule update --init whisper.cpp
fi

# Always start with a clean build to avoid stale cmake cache
rm -rf "$BUILD_DIR"
mkdir -p "$BUILD_DIR"

CMAKE_ARGS=(
    -DCMAKE_BUILD_TYPE=Release
    -DBUILD_SHARED_LIBS=OFF   # statically link whisper/ggml — binary needs only SDL2 + libc from system
    -DWHISPER_SDL2=ON
    -DGGML_CUDA=OFF
    -DGGML_VULKAN=OFF
    -DGGML_METAL=OFF
)
[ "$BACKEND" = "cuda" ]   && CMAKE_ARGS+=(-DGGML_CUDA=ON)
[ "$BACKEND" = "vulkan" ] && CMAKE_ARGS+=(-DGGML_VULKAN=ON)

cmake -S "$WHISPER_DIR" -B "$BUILD_DIR" "${CMAKE_ARGS[@]}"
cmake --build "$BUILD_DIR" --target whisper-stream -j"$(nproc)"

echo "Built: $BUILD_DIR/bin/whisper-stream"

# ── 6. Download and convert models ────────────────────────────────────────
echo ""
"$SCRIPT_DIR/setup.sh"

echo ""
echo "=============================================="
echo "  Build complete! Run ./run_translator.sh     "
echo "=============================================="
