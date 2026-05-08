#!/usr/bin/env python3
"""
Convert an IATE TBX export (EN/ES) to glossary.json.

Usage:
    python3 import_iate.py [IATE_download.zip]

Auto-detects the ZIP in models/ if no argument is given.
"""

import sys
import json
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

OUT_PATH = Path(__file__).parent / "glossary.json"
NS       = "urn:iso:std:iso:30042:ed-2"
T        = f"{{{NS}}}"          # tag prefix: {urn:...}tagname

# ── Subject field → category ───────────────────────────────────────────────
MEDICAL_KW    = {"medic", "health", "pharma", "anatomy", "allerg", "pathol",
                 "dentist", "nurs", "clinic", "therapeut", "hospital",
                 "disease", "surgery", "patient", "drug", "toxicol",
                 "oncolog", "cardiol", "neurol", "immunol", "occupational"}
LEGAL_KW      = {"law", "legal", "court", "criminal", "judicial", "penal",
                 "convention", "treaty", "litigation", "jurisdict", "statute",
                 "arbitrat", "contract", "tort"}
FINANCIAL_KW  = {"financ", "account", "bank", "insur", "econom", "monetary",
                 "budget", "tax", "fiscal", "invest", "audit", "credit",
                 "crypto", "pension", "stock", "market", "fund", "asset",
                 "liabilit", "mortgage", "trade"}

def categorise(subject_field: str) -> str | None:
    s = subject_field.lower()
    # occupational safety without medical context → skip (too generic)
    if "occupational safety" in s and not any(k in s for k in MEDICAL_KW - {"occupational"}):
        return None
    scores = {"medical": 0, "legal": 0, "financial": 0}
    for token in re.split(r"[;,\s]+", s):
        for kw in MEDICAL_KW:
            if kw in token:
                scores["medical"] += 1
        for kw in LEGAL_KW:
            if kw in token:
                scores["legal"] += 1
        for kw in FINANCIAL_KW:
            if kw in token:
                scores["financial"] += 1
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else None


# ── TBX parsing ────────────────────────────────────────────────────────────

def parse_lang_sec(lang_sec: ET.Element) -> dict:
    """Return {main_term, acronyms, aliases} for one <langSec> element."""
    full_forms, short_forms, abbrevs = [], [], []

    for ts in lang_sec.findall(f"{T}termSec"):
        term_el = ts.find(f"{T}term")
        if term_el is None or not (term_el.text or "").strip():
            continue
        text = term_el.text.strip()

        ttype = ""
        tn = ts.find(f"{T}termNote")
        if tn is not None:
            ttype = (tn.text or "").strip().lower()

        if ttype in ("abbreviation", "acronym"):
            abbrevs.append(text)
        elif ttype in ("shortform", "short form"):
            short_forms.append(text)
        else:                          # fullForm, phrase, formula, term, ""
            full_forms.append(text)

    main   = (full_forms or short_forms or abbrevs or [""])[0]
    rest   = (full_forms[1:] if full_forms else []) + short_forms
    return {"term": main, "acronyms": abbrevs, "aliases": rest}


def parse_entry(raw_xml: str) -> dict | None:
    try:
        el = ET.fromstring(f'<root xmlns="{NS}">' + raw_xml + "</root>")
    except ET.ParseError:
        return None

    concept = el.find(f"{T}conceptEntry")
    if concept is None:
        return None

    # Subject field
    subject = ""
    for d in concept.findall(f"{T}descrip"):
        if d.get("type") == "subjectField":
            subject = (d.text or "").strip()
            break
    category = categorise(subject)
    if not category:
        return None

    # Language sections
    en_data, es_data = None, None
    for ls in concept.findall(f"{T}langSec"):
        lang = ls.get("{http://www.w3.org/XML/1998/namespace}lang", "").lower()
        if lang == "en":
            en_data = parse_lang_sec(ls)
        elif lang == "es":
            es_data = parse_lang_sec(ls)

    if not en_data or not es_data:
        return None
    if not en_data["term"] or not es_data["term"]:
        return None

    slug = re.sub(r"[^a-z0-9]+", "_", en_data["term"].lower()).strip("_")

    return {
        "id":          slug,
        "category":    category,
        "term":        en_data["term"],
        "acronyms_en": en_data["acronyms"],
        "aliases_en":  en_data["aliases"],
        "term_es":     es_data["term"],
        "acronyms_es": es_data["acronyms"],
        "aliases_es":  es_data["aliases"],
        "definition":  "",
    }


# ── Main ───────────────────────────────────────────────────────────────────

def open_tbx(path: str) -> str:
    p = Path(path)
    if p.suffix.lower() == ".zip":
        with zipfile.ZipFile(p) as zf:
            tbx_names = [n for n in zf.namelist() if n.lower().endswith(".tbx")]
            if not tbx_names:
                sys.exit("No .tbx file found inside the ZIP.")
            print(f"Reading {tbx_names[0]} …")
            with zf.open(tbx_names[0]) as f:
                return f.read().decode("utf-8")
    return p.read_text(encoding="utf-8")


def main():
    if len(sys.argv) >= 2:
        src = sys.argv[1]
    else:
        models_dir = Path(__file__).parent / "models"
        candidates = list(models_dir.glob("IATE*.zip")) + \
                     list(models_dir.glob("iate*.zip")) + \
                     list(models_dir.glob("*.tbx"))
        if not candidates:
            sys.exit("No IATE file found in models/. Pass the path as argument.")
        src = str(candidates[0])
        print(f"Auto-detected: {src}")

    content = open_tbx(src)

    print("Parsing entries …")
    raw_entries = re.findall(r"<conceptEntry[^>]*>.*?</conceptEntry>", content)
    print(f"Found {len(raw_entries)} conceptEntry blocks")

    entries, seen_ids = [], set()
    for raw in raw_entries:
        e = parse_entry(raw)
        if e is None or e["id"] in seen_ids:
            continue
        seen_ids.add(e["id"])
        entries.append(e)

    entries.sort(key=lambda e: (e["category"], e["term"].lower()))

    by_cat = {}
    for e in entries:
        by_cat[e["category"]] = by_cat.get(e["category"], 0) + 1

    print(f"\nKept {len(entries)} entries:")
    for cat in ("medical", "legal", "financial"):
        print(f"  {cat}: {by_cat.get(cat, 0)}")
    print(f"  (skipped {len(raw_entries) - len(entries)} — no EN+ES or outside target domains)")

    with open(OUT_PATH, "w", encoding="utf-8") as f:
        json.dump(entries, f, ensure_ascii=False, indent=2)
    print(f"\nWritten → {OUT_PATH}")


if __name__ == "__main__":
    main()
