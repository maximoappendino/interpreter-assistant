#!/usr/bin/env python3
"""Spanish STT using Vosk – streams recognized text to stdout."""

import sys
import json
import queue
import os
import tomllib

import sounddevice as sd
import vosk

BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def load_settings():
    with open(os.path.join(BASE_DIR, "settings.toml"), "rb") as f:
        return tomllib.load(f)["vosk"]


def main():
    cfg = load_settings()
    model_path = os.path.join(BASE_DIR, "models", cfg["model"])
    sample_rate = cfg["sample_rate"]
    block_size = cfg["block_size"]

    if not os.path.isdir(model_path):
        print(f"Error: Vosk model not found at {model_path}", file=sys.stderr)
        print("Run ./setup.sh to download it.", file=sys.stderr)
        sys.exit(1)

    model = vosk.Model(model_path)
    rec = vosk.KaldiRecognizer(model, sample_rate)
    q = queue.Queue()

    def callback(indata, frames, time, status):
        q.put(bytes(indata))

    print("--- Vosk Spanish STT ready ---", file=sys.stderr)

    with sd.RawInputStream(samplerate=sample_rate, blocksize=block_size,
                           dtype="int16", channels=1, callback=callback):
        try:
            while True:
                data = q.get()
                if rec.AcceptWaveform(data):
                    result = json.loads(rec.Result())
                    text = result.get("text", "").strip()
                    if text:
                        print(text, flush=True)
        except KeyboardInterrupt:
            print("\nStopping...", file=sys.stderr)


if __name__ == "__main__":
    main()
