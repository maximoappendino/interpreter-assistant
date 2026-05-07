# Real-Time Offline Interpreter Assistant

Terminal-based real-time speech interpretation between English and Spanish. Fully offline — no cloud, no internet required after setup.

## How it works

```
English mic  →  whisper-stream (whisper.cpp)  →  CTranslate2 OPUS-MT  →  terminal
Spanish mic  →  vosk_stream.py  (Vosk)         →  CTranslate2 OPUS-MT  →  terminal
```

Original text is printed in **blue** (English) or **orange** (Spanish). Translation is printed in **white**.

## Requirements

- Linux x86_64
- Python 3.11 or newer
- Internet connection for first-time model download (~800 MB total)
- SDL2 (installed automatically by `build.sh`)
- For GPU acceleration: CUDA Toolkit (NVIDIA) or Vulkan drivers (AMD/Intel/NVIDIA)

## Setup

```bash
git clone https://github.com/maximoappendino/interpreter-assistant.git
cd interpreter-assistant
./build.sh
```

`build.sh` will:
1. Install system dependencies (detects apt / dnf / pacman)
2. Ask which GPU backend to use (CPU / CUDA / Vulkan)
3. Create a Python virtual environment and install dependencies
4. Clone and compile whisper.cpp
5. Download and convert translation models

## Usage

```bash
./run_translator.sh
```

Select direction (English→Spanish or Spanish→English) and press Enter.

## Configuration

Edit `settings.toml` to change models or tuning parameters without touching any scripts.

```toml
[whisper]
model = "base.en"   # or "large-v3-turbo" for higher accuracy
threads = 4
step_ms = 0         # 0 = VAD mode
length_ms = 5000

[vosk]
model = "vosk-model-small-es-0.42"
sample_rate = 16000
block_size = 8000
```

## Routing system audio

By default the tool listens to your default microphone. To capture audio from an app or a video call, start the tool and then use **pavucontrol** or **helvum** to reroute the `whisper-stream` or `vosk` recording source to a monitor output.

## Components

| Role | Tool |
|---|---|
| English STT | whisper.cpp `whisper-stream` |
| Spanish STT | Vosk |
| Translation | CTranslate2 + Helsinki-NLP OPUS-MT |
| Audio capture | SDL2 (whisper) / sounddevice (Vosk) |
