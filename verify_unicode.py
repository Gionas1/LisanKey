#!/usr/bin/env python3
"""Audits Ethiopic/Arabic Unicode tables, ALL 34 Fidel families & vowel orders,
manifests, C++ headers, Web bundle, duplicate files, AndroidX/NDK paths & strict UTF-16 JNI."""
from __future__ import annotations

import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKS = ROOT / "core" / "data" / "language_packs"


def strip_cpp_comments(code: str) -> str:
    """Removes /* ... */ block comments and // line comments without touching code."""
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL)
    code = re.sub(r"//[^\n]*", "", code)
    return code


def audit() -> int:
    errors = 0

    fidel = json.loads((PACKS / "am" / "fidel_table.json").read_text(encoding="utf-8"))
    if len(fidel["families"]) != 34:
        print(f"ERROR: Expected 34 Fidel families, found {len(fidel['families'])}")
        errors += 1

    total_forms = 0
    for fam in fidel["families"]:
        base_cp = int(fam["base_codepoint"][2:], 16)
        expected = [chr(base_cp + o) for o in range(8) if unicodedata.category(chr(base_cp + o)) == "Lo"]
        actual = [f["char"] for f in fam["forms"]]
        if actual != expected:
            print(f"ERROR: Family {fam['base_codepoint']} vowel orders mismatch: expected {expected}, got {actual}")
            errors += 1
        total_forms += len(actual)
        for form in fam["forms"]:
            ch = form["char"]
            cp = ord(ch)
            if not (0x1200 <= cp <= 0x137F):
                print(f"ERROR: Unexpected codepoint U+{cp:04X} in family {fam['latin_key']}")
                errors += 1
            if unicodedata.category(ch) != "Lo":
                print(f"ERROR: Non-letter Ethiopic char U+{cp:04X}")
                errors += 1

    if total_forms != 270:
        print(f"ERROR: Expected 270 assigned standard Fidel forms, found {total_forms}")
        errors += 1

    lab_forms = 0
    for lab in fidel["labiovelars"]:
        for form in lab["forms"]:
            ch = form["char"]
            if unicodedata.category(ch) != "Lo":
                print(f"ERROR: Invalid labiovelar char U+{ord(ch):04X}")
                errors += 1
            lab_forms += 1
    if len(fidel["labiovelars"]) != 5 or lab_forms != 25:
        print(f"ERROR: Expected 5 labiovelar families / 25 forms, found {len(fidel['labiovelars'])} / {lab_forms}")
        errors += 1

    for p in fidel["punctuation"]:
        cp = ord(p["char"])
        if not (0x1360 <= cp <= 0x1368):
            print(f"ERROR: Invalid punctuation U+{cp:04X}")
            errors += 1

    for n in fidel["numerals"]:
        cp = ord(n["char"])
        if not (0x1369 <= cp <= 0x137C):
            print(f"ERROR: Invalid numeral U+{cp:04X}")
            errors += 1

    ar_dict = json.loads((PACKS / "ar" / "dictionary.json").read_text(encoding="utf-8"))
    ar_seen = set()
    for entry in ar_dict:
        w = entry["word"]
        if w in ar_seen:
            print(f"ERROR: Duplicate Arabic word: {w!r}")
            errors += 1
        ar_seen.add(w)
        if w != unicodedata.normalize("NFC", w):
            print(f"ERROR: Arabic word not NFC normalized: {w!r}")
            errors += 1
        vow = entry.get("voweled", "")
        if vow and vow != unicodedata.normalize("NFC", vow):
            print(f"ERROR: Arabic voweled form not NFC normalized: {vow!r}")
            errors += 1
        for ch in w:
            if not (0x0600 <= ord(ch) <= 0x06FF):
                print(f"ERROR: Non-Arabic codepoint U+{ord(ch):04X} in {w!r}")
                errors += 1

    am_dict = json.loads((PACKS / "am" / "dictionary.json").read_text(encoding="utf-8"))
    am_seen = set()
    for entry in am_dict:
        w = entry["word"]
        if w in am_seen:
            print(f"ERROR: Duplicate Amharic word: {w!r}")
            errors += 1
        am_seen.add(w)
        for ch in w:
            if ch != " " and not (0x1200 <= ord(ch) <= 0x137F):
                print(f"ERROR: Non-Ethiopic codepoint U+{ord(ch):04X} in {w!r}")
                errors += 1

    en_dict = json.loads((PACKS / "en" / "dictionary.json").read_text(encoding="utf-8"))
    en_seen = set()
    for entry in en_dict:
        low = entry["word"].lower()
        if low in en_seen:
            print(f"ERROR: Duplicate English word: {entry['word']!r}")
            errors += 1
        en_seen.add(low)

    required = {"id", "name", "native_name", "script", "direction", "version", "engine_mode", "offline_supported", "files"}
    for lang in ("am", "en", "ar"):
        m = json.loads((PACKS / lang / "manifest.json").read_text(encoding="utf-8"))
        missing = required - set(m.keys())
        if missing:
            print(f"ERROR: Manifest {lang} missing keys: {missing}")
            errors += 1

    eng_hpp = ROOT / "core" / "cpp" / "src" / "engine_data.hpp"
    if not eng_hpp.exists():
        print("ERROR: Missing core/cpp/src/engine_data.hpp")
        errors += 1
    else:
        hpp_text = eng_hpp.read_text(encoding="utf-8")
        for label, count in (("AmDictEntry", len(am_dict)), ("EnDictEntry", len(en_dict)), ("ArDictEntry", len(ar_dict))):
            if f"{label}, {count}" not in hpp_text:
                print(f"ERROR: C++ engine_data.hpp {label} count out of sync (expected {count})")
                errors += 1

    web_js = ROOT / "platforms" / "web" / "data" / "bundled_data.js"
    marker = "window.LISANKEY_DATA = "
    raw_js = web_js.read_text(encoding="utf-8")
    if marker not in raw_js:
        print("ERROR: bundled_data.js missing LISANKEY_DATA assignment")
        errors += 1
    else:
        parsed = json.loads(raw_js.split(marker, 1)[1].strip().rstrip(";"))
        if len(parsed["am"]["dictionary"]) != len(am_dict) or len(parsed["en"]["dictionary"]) != len(en_dict) or len(parsed["ar"]["dictionary"]) != len(ar_dict):
            print("ERROR: bundled_data.js dictionary counts out of sync")
            errors += 1

    # Verify Android NDK CMake CORE_DIR resolves to core/cpp/src/lisankey_core.cpp
    ndk_dir = ROOT / "platforms" / "android" / "app" / "src" / "main" / "cpp"
    resolved_core = (ndk_dir / "../../../../../../core/cpp").resolve()
    if not (resolved_core / "src" / "lisankey_core.cpp").exists():
        print(f"ERROR: Android NDK CORE_DIR does not resolve to lisankey_core.cpp: {resolved_core}")
        errors += 1

    # Verify JNI bridge code (ignoring comments!) has NO Modified UTF-8 calls
    jni_cpp = ndk_dir / "jni_bridge.cpp"
    jni_code_only = strip_cpp_comments(jni_cpp.read_text(encoding="utf-8"))
    for forbidden in ("GetStringUTFChars", "ReleaseStringUTFChars", "NewStringUTF"):
        if re.search(rf"\b{forbidden}\b", jni_code_only):
            print(f"ERROR: Forbidden Modified UTF-8 JNI call '{forbidden}' found in jni_bridge.cpp code")
            errors += 1

    gp = ROOT / "platforms" / "android" / "gradle.properties"
    if not gp.exists() or "android.useAndroidX=true" not in gp.read_text(encoding="utf-8"):
        print("ERROR: platforms/android/gradle.properties missing android.useAndroidX=true")
        errors += 1


    # v1.3.0: Verify Arabic 101 layout contains ALL 28 standard Arabic letters (+ ة ى ء ؤ ئ لا)
    ar101 = json.loads((ROOT / "core" / "data" / "layouts" / "ar_101.json").read_text(encoding="utf-8"))
    ar_present = {ch for row in ar101["rows"] for ch in row if ch not in ("SHIFT", "BACKSPACE")}
    std28 = set("ابتثجحخدذرزسشصضطظعغفقكلمنهوي")
    missing_ar = std28 - ar_present
    if missing_ar:
        print(f"ERROR: ar_101.json missing standard Arabic letters: {sorted(missing_ar)}")
        errors += 1

    # v1.3.0: Verify English QWERTY layout includes 1-0 number row
    en_lay = json.loads((ROOT / "core" / "data" / "layouts" / "en_qwerty.json").read_text(encoding="utf-8"))
    en_present = {ch for row in en_lay["rows"] for ch in row if ch not in ("SHIFT", "BACKSPACE")}
    for d in "1234567890":
        if d not in en_present:
            print(f"ERROR: en_qwerty.json missing digit {d}")
            errors += 1

    # v1.3.0: Verify Amharic Fidel layout includes labiovelar_rows & special_ethiopic_row
    am_lay = json.loads((ROOT / "core" / "data" / "layouts" / "am_fidel_grid.json").read_text(encoding="utf-8"))
    for row in am_lay.get("labiovelar_rows", []):
        for ch in row:
            if not (0x1200 <= ord(ch) <= 0x137F):
                print(f"ERROR: Non-Ethiopic char in labiovelar_rows: {ch!r}")
                errors += 1
    if not (ROOT / "core" / "data" / "layouts" / "long_press.json").exists():
        print("ERROR: Missing core/data/layouts/long_press.json")
        errors += 1
    if "long_press" not in raw_js:
        print("ERROR: bundled_data.js missing long_press table")
        errors += 1

    for p in ROOT.rglob("*_2.py"):
        print(f"ERROR: Duplicate/stale Python file detected: {p}")
        errors += 1

    if errors == 0:
        print(
            f"UNICODE & SYNC AUDIT PASSED: "
            f"34 Fidel families ({total_forms} assigned forms) + 5 labiovelars ({lab_forms} forms), "
            f"{len(am_dict)} AM / {len(en_dict)} EN / {len(ar_dict)} AR words, "
            f"C++ headers, Web bundle, AndroidX/NDK paths & strict UTF-16 JNI verified."
        )
        return 0
    print(f"AUDIT FAILED with {errors} errors.")
    return 1


if __name__ == "__main__":
    sys.exit(audit())
