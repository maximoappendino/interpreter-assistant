#!/usr/bin/env python3
"""Real-time translation bridge: reads transcribed text from stdin, prints bilingual output."""

import sys
import os
import argparse
import tomllib
import ctranslate2
import sentencepiece as spm
import glossary as gls

BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
MODELS_DIR = os.path.join(BASE_DIR, "models")

BLUE   = "\033[94m"
ORANGE = "\033[38;5;214m"
WHITE  = "\033[97m"
BOLD   = "\033[1m"
RESET  = "\033[0m"


def load_settings():
    with open(os.path.join(BASE_DIR, "settings.toml"), "rb") as f:
        return tomllib.load(f)


def load_model(source_lang, target_lang):
    model_dir = os.path.join(MODELS_DIR, f"ct2-opus-mt-{source_lang}-{target_lang}")
    translator = ctranslate2.Translator(model_dir, device="cpu")
    src_sp = spm.SentencePieceProcessor()
    src_sp.Load(os.path.join(model_dir, "source.spm"))
    tgt_sp = spm.SentencePieceProcessor()
    tgt_sp.Load(os.path.join(model_dir, "target.spm"))
    return translator, src_sp, tgt_sp


def translate(text, translator, src_sp, tgt_sp):
    # Marian/OPUS-MT models require </s> appended or they loop indefinitely
    tokens = src_sp.Encode(text, out_type=str) + ["</s>"]
    results = translator.translate_batch([tokens])
    return tgt_sp.Decode(results[0].hypotheses[0])


def parse_whisper_line(line):
    """Extract text from whisper-stream timestamped output: '[ts --> ts]  text'"""
    if line.startswith("[") and "]  " in line:
        parts = line.split("]  ", 1)
        return parts[1].strip() if len(parts) > 1 else ""
    return line


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-lang", default="en", choices=["en", "es"])
    args = parser.parse_args()

    source_lang = args.source_lang
    target_lang = "es" if source_lang == "en" else "en"
    orig_color  = BLUE if source_lang == "en" else ORANGE

    settings      = load_settings()
    panel_pos     = settings.get("glossary", {}).get("panel_position", "top")

    print(f"--- Loading CTranslate2 ({source_lang} -> {target_lang}) ---", flush=True)
    translator, src_sp, tgt_sp = load_model(source_lang, target_lang)
    print("--- Ready! Waiting for transcription... ---", flush=True)

    try:
        for line in sys.stdin:
            text = line.strip()
            if not text or text == "[Start speaking]" or text.startswith("###"):
                continue
            text = parse_whisper_line(text)
            if not text:
                continue
            try:
                translation = translate(text, translator, src_sp, tgt_sp)
            except Exception:
                continue

            matches = gls.find_matches(text) or gls.find_matches(translation)

            if matches:
                panel        = gls.render_panel(matches)
                hi_text      = gls.highlight(text,        orig_color)
                hi_trans     = gls.highlight(translation, WHITE)

                if panel_pos == "top":
                    print(f"\n{panel}")
                print(f"\n{BOLD}{orig_color}{hi_text}{RESET}")
                print(f"{BOLD}{WHITE}{hi_trans}{RESET}")
                if panel_pos == "bottom":
                    print(f"\n{panel}")
            else:
                print(f"\n{BOLD}{orig_color}{text}{RESET}")
                print(f"{BOLD}{WHITE}{translation}{RESET}")

            sys.stdout.flush()
    except KeyboardInterrupt:
        print("\nStopping...", file=sys.stderr)


if __name__ == "__main__":
    main()
