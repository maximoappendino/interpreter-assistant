# Real-Time Offline Interpreter Assistant

Terminal-based real-time speech interpretation between English and Spanish. Fully offline — no cloud, no internet required after setup.

## How it works

```
English mic  →  whisper-stream (whisper.cpp)  →  CTranslate2 OPUS-MT  →  terminal
Spanish mic  →  vosk_stream.py  (Vosk)         →  CTranslate2 OPUS-MT  →  terminal
```

Original text is printed in **blue** (English) or **orange** (Spanish). Translation is printed in **white**. Recognized terminology from the glossary is highlighted in **green** and shown in a panel with the English term, acronyms, and Spanish equivalent.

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
3. Create a Python virtual environment and install Python packages
4. Compile `whisper-stream` from the bundled whisper.cpp source
5. Download and convert the Helsinki-NLP OPUS-MT translation models
6. Download the Vosk Spanish speech model

## Usage

```bash
./run_translator.sh
```

Select direction (English→Spanish or Spanish→English) and press Enter. Press `Ctrl+C` to stop.

## Configuration

Edit `settings.toml` to change models or tuning parameters without touching any scripts.

```toml
[whisper]
model = "base.en"   # filename without path — must exist in models/ as ggml-<model>.bin
threads = 4         # CPU threads for inference
step_ms = 0         # 0 = VAD mode (transcribes only when speech is detected)
length_ms = 5000    # audio window length in ms

[vosk]
model = "vosk-model-small-es-0.42"   # directory name in models/
sample_rate = 16000                   # must match what Vosk expects (16000 Hz)
block_size = 8000                     # audio frames per callback; lower = more responsive

[glossary]
panel_position = "top"   # show terminology panel above ("top") or below ("bottom") the text
```

---

## Models

All models live in the `models/` directory, which is git-ignored (not committed to the repo). Download and place them manually as described below.

### Whisper (English STT)

Whisper models recognize English speech and are used when running English→Spanish. Download the GGML versions from the whisper.cpp model list:

```
https://huggingface.co/ggerganov/whisper.cpp/tree/main
```

| Model file | Size | Notes |
|---|---|---|
| `ggml-base.en.bin` | ~142 MB | Default. Fast, good accuracy for clear speech. |
| `ggml-small.en.bin` | ~244 MB | Better accuracy, slightly slower. |
| `ggml-medium.en.bin` | ~769 MB | High accuracy, noticeably slower on CPU. |
| `ggml-large-v3-turbo.bin` | ~809 MB | Best accuracy, requires more RAM. |

Place the downloaded `.bin` file in `models/`, then update `settings.toml`:

```toml
[whisper]
model = "large-v3-turbo"   # becomes models/ggml-large-v3-turbo.bin
```

Alternatively, use the downloader bundled with whisper.cpp:

```bash
bash whisper.cpp/models/download-ggml-model.sh base.en
mv ggml-base.en.bin models/
```

### Vosk (Spanish STT)

Vosk models recognize Spanish speech and are used when running Spanish→English. Download from:

```
https://alphacephei.com/vosk/models
```

| Model directory | Size | Notes |
|---|---|---|
| `vosk-model-small-es-0.42` | ~39 MB | Default. Lightweight, reasonable accuracy. |
| `vosk-model-es-0.42` | ~1.4 GB | Full model, higher accuracy. |

Download the zip, extract it, and place the resulting directory inside `models/`:

```
models/
└── vosk-model-small-es-0.42/
    ├── am/
    ├── conf/
    ├── graph/
    └── ...
```

Then update `settings.toml`:

```toml
[vosk]
model = "vosk-model-es-0.42"   # directory name inside models/
```

### Translation models (OPUS-MT)

The EN↔ES translation models are downloaded and converted automatically by `setup.sh` (called at the end of `build.sh`). You do not need to download these manually.

If you want to re-run model setup without rebuilding whisper.cpp:

```bash
./setup.sh
```

The converted models will be placed in:

```
models/
├── ct2-opus-mt-en-es/   # English → Spanish
└── ct2-opus-mt-es-en/   # Spanish → English
```

---

## Glossary / Terminology

The glossary highlights domain-specific terms (medical, legal, financial) in real time and shows a panel with the English term, acronyms, and Spanish translation.

### Updating the glossary from IATE

The glossary is populated from the [IATE EU terminology database](https://iate.europa.eu), which contains tens of thousands of validated terms across all EU official languages.

**Step 1 — Download from IATE**

1. Go to [https://iate.europa.eu/download-iate](https://iate.europa.eu/download-iate)
2. Log in or create a free account
3. Under **Languages**, select **English** and **Spanish**
4. Under **Collections / Subject fields**, select the domains you need (Medicine, Law, Finance, etc.)
5. Set the export format to **TBX**
6. Download the ZIP file

**Step 2 — Place the file**

Move the downloaded ZIP into the `models/` directory. The filename does not matter as long as it starts with `IATE` or `iate` and ends in `.zip`:

```
models/
└── IATE_download.zip
```

**Step 3 — Import**

Run the importer. It reads the TBX file inside the ZIP and writes `glossary.json`:

```bash
venv/bin/python3 import_iate.py
```

Or pass the path explicitly:

```bash
venv/bin/python3 import_iate.py models/IATE_download.zip
```

The importer filters entries to only keep those with both English and Spanish terms that fall into the medical, legal, or financial domains. Everything else is skipped.

**Refreshing the glossary**

To update the glossary after downloading a new IATE export, just replace the ZIP in `models/` and re-run `import_iate.py`. The old `glossary.json` will be overwritten.

---

## Scripts reference

| Script | Purpose | When to run |
|---|---|---|
| `build.sh` | Full first-time setup: installs system deps, compiles whisper.cpp, creates venv, installs Python packages, downloads and converts models | Once, after cloning |
| `setup.sh` | Models only: downloads and converts OPUS-MT translation models and the Vosk Spanish model | When you want to refresh models without rebuilding whisper.cpp |
| `run_translator.sh` | Starts the interpreter. Prompts for direction (EN→ES or ES→EN), then launches the STT + translation pipeline | Every session |
| `import_iate.py` | Converts an IATE TBX export (ZIP or .tbx file) into `glossary.json` | After downloading a new IATE export |
| `translate_bridge.py` | Translation pipeline — reads transcribed text from stdin, translates, prints bilingual output with glossary highlighting | Called automatically by `run_translator.sh` |
| `vosk_stream.py` | Spanish STT — captures mic audio and streams recognized text to stdout | Called automatically by `run_translator.sh` |
| `glossary.py` | Glossary matching and panel rendering library | Imported by `translate_bridge.py`; not run directly |

## Routing system audio

By default the tool listens to your default microphone. To capture audio from an app or a video call, start the tool and then use **pavucontrol** or **helvum** to reroute the `whisper-stream` or `vosk` recording source to a monitor output.

## Components

| Role | Tool |
|---|---|
| English STT | whisper.cpp `whisper-stream` |
| Spanish STT | Vosk |
| Translation | CTranslate2 + Helsinki-NLP OPUS-MT |
| Terminology | IATE EU database (TBX → glossary.json) |
| Audio capture | SDL2 (whisper) / sounddevice (Vosk) |
