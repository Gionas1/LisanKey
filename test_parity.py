#!/usr/bin/env python3
"""
Python <-> C++17 Behavioral Parity Test Suite for LisanKey v1.1.0.

Compiles core/cpp/tools/lk_cpp_cli.cpp (or uses LISANKEY_CPP_CLI env var)
and verifies identical top predictions, language detection, BiDi direction,
ambiguity flagging, Ethiopic numerals, segmentation, abbreviations,
Arabic normalization/tashkeel/Arabizi, English autocorrect, and privacy suppression.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORE_PY = ROOT / "core" / "python"
CORE_CPP = ROOT / "core" / "cpp"
sys.path.insert(0, str(CORE_PY))

from lisankey_engine import InputContext, InputMode, LanguageId, LisanKeyEngine
from lisankey_engine.amharic import ethiopic_to_int, int_to_ethiopic
from lisankey_engine.arabic import to_arabic_indic_digits
from lisankey_engine.bidi import detect_base_direction
from lisankey_engine.unicode_utils import normalize_arabic, strip_arabic_tashkeel


def ensure_cpp_cli() -> Path:
    env_bin = os.environ.get("LISANKEY_CPP_CLI")
    if env_bin and Path(env_bin).exists():
        return Path(env_bin)
    cmake_bin = CORE_CPP / "build" / "lk_cpp_cli"
    if cmake_bin.exists():
        return cmake_bin
    out_bin = Path(tempfile.gettempdir()) / "lk_cpp_cli_parity"
    cmd = [
        "g++", "-std=c++17", "-Wall", "-Wextra", "-Werror", "-O2",
        "-I", str(CORE_CPP / "include"), "-I", str(CORE_CPP / "src"),
        str(CORE_CPP / "src" / "lisankey_core.cpp"),
        str(CORE_CPP / "tools" / "lk_cpp_cli.cpp"),
        "-o", str(out_bin),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Failed to compile lk_cpp_cli:\n{res.stderr}")
    return out_bin


def run_cpp(cli: Path, *args: str) -> str:
    res = subprocess.run([str(cli), *args], capture_output=True, text=True, check=True)
    return res.stdout.rstrip("\n")


def main() -> int:
    cli = ensure_cpp_cli()
    py_engine = LisanKeyEngine()
    failures = 0
    checks = 0

    def check(label: str, py_val, cpp_val) -> None:
        nonlocal failures, checks
        checks += 1
        if py_val != cpp_val:
            failures += 1
            print(f"PARITY MISMATCH [{label}]: python={py_val!r}  cpp={cpp_val!r}")

    # Version check
    check("version", "1.3.0", run_cpp(cli, "version"))

    # Full token processing matrix: (lang, mode, token, before, sensitive, incognito)
    matrix = [
        ("am", "phonetic", "selam", "", 0, 0),
        ("am", "phonetic", "hager", "", 0, 0),
        ("am", "phonetic", "tsehay", "", 0, 0),
        ("am", "phonetic", "ameseginalehu", "", 0, 0),
        ("am", "phonetic", "enameseginalehu", "", 0, 0),
        ("am", "phonetic", "enameseginalen", "", 0, 0),
        ("am", "phonetic", "ethiopia", "", 0, 0),
        ("am", "phonetic", "buna", "", 0, 0),
        ("am", "phonetic", "ha", "", 0, 0),
        ("am", "phonetic", "se", "", 0, 0),
        ("am", "phonetic", "endew", "", 0, 0),
        ("am", "phonetic", "selamnew", "", 0, 0),
        ("am", "phonetic", "mekele", "", 0, 0),
        ("am", "phonetic", "hawassa", "", 0, 0),
        ("am", "phonetic", "yistilign", "", 0, 0),
        ("am", "phonetic", "adama", "", 0, 0),
        ("am", "phonetic", "meskerem", "", 0, 0),
        ("am", "phonetic", "mekina", "", 0, 0),
        ("am", "direct", "ሰላማ", "", 0, 0),
        ("am", "direct", "ሠላም", "", 0, 0),
        ("ar", "direct", "اديس", "", 0, 0),
        ("ar", "direct", "مرحب", "", 0, 0),
        ("ar", "arabizi", "mabrook", "", 0, 0),
        ("auto", "phonetic", "zxq", "ሰላም", 0, 0),
        ("auto", "direct", "zxq", "مرحبا", 0, 0),
        ("en", "direct", "school", "", 0, 0),
        ("am", "direct", "", "አዲስ", 0, 0),
        ("am", "direct", "ዓ.ም.", "", 0, 0),
        ("ar", "arabizi", "mar7aba", "", 0, 0),
        ("ar", "arabizi", "3arabi", "", 0, 0),
        ("ar", "arabizi", "shukran", "", 0, 0),
        ("ar", "direct", "", "السلام", 0, 0),
        ("ar", "direct", "الس", "", 0, 0),
        ("en", "direct", "dont", "", 0, 0),
        ("en", "direct", "keybord", "", 0, 0),
        ("en", "direct", "keyb", "", 0, 0),
        ("en", "direct", "", "thank", 0, 0),
        ("auto", "phonetic", "selam", "", 0, 0),
        ("auto", "arabizi", "mar7aba", "", 0, 0),
        ("auto", "direct", "مرحبا", "", 0, 0),
        ("auto", "direct", "keyboard", "", 0, 0),
        ("en", "direct", "secret", "", 1, 0),
        ("am", "phonetic", "selam", "", 0, 1),
    ]

    for lang, mode, tok, before, sens, incog in matrix:
        py_r = py_engine.process_token(
            tok,
            InputContext(
                text_before_cursor=before,
                preferred_language=LanguageId(lang),
                preferred_mode=InputMode(mode),
                is_sensitive_field=bool(sens),
                is_incognito=bool(incog),
            ),
        )
        cpp_r = json.loads(run_cpp(cli, "process", lang, mode, tok, before, str(sens), str(incog)))
        tag = f"{lang}/{mode}/{tok!r}/{before!r}/s={sens}/i={incog}"
        check(f"{tag}.lang", py_r.active_language.value, cpp_r["active_language"])
        check(f"{tag}.dir", py_r.direction.value, cpp_r["direction"])
        check(f"{tag}.suppressed", py_r.privacy_suppressed, cpp_r["privacy_suppressed"])
        check(f"{tag}.ambig", py_r.ambiguity_detected, cpp_r["ambiguity_detected"])
        py_top = py_r.candidates[0].text if py_r.candidates else None
        cpp_top = cpp_r["candidates"][0]["text"] if cpp_r["candidates"] else None
        check(f"{tag}.top", py_top, cpp_top)

    # Segmentation
    for s in ("የኢትዮጵያ", "በአዲስ", "ሰላም፡አለም"):
        check(f"seg.{s}", py_engine.am.segment(s), run_cpp(cli, "segment", s).split("\n"))

    # Abbreviations
    for ab in ("ዓ.ም.", "ዶ/ር", "ወ/ሮ", "ኢ/ያ", "አ/አ"):
        check(f"abbr.{ab}", py_engine.am.expand_abbreviation(ab), run_cpp(cli, "abbr", ab))

    # Ethiopic numerals roundtrip
    for n in (1, 10, 24, 100, 1999, 2026, 10000):
        eth_py = int_to_ethiopic(n)
        check(f"eth.{n}", eth_py, run_cpp(cli, "eth", str(n)))
        check(f"eth2int.{n}", str(ethiopic_to_int(eth_py)), run_cpp(cli, "eth2int", eth_py))

    # Arabic helpers & BiDi
    check("strip_tashkeel", strip_arabic_tashkeel("السَّلَام"), run_cpp(cli, "strip_tashkeel", "السَّلَام"))
    check("norm_ar", normalize_arabic("أديس"), run_cpp(cli, "norm_ar", "أديس"))
    check("ar_digits", to_arabic_indic_digits("2026"), run_cpp(cli, "ar_digits", "2026"))
    check("punct.am.dot", py_engine.am.convert_punctuation("."), run_cpp(cli, "punct", "am", "."))
    check("punct.ar.q", py_engine.ar.convert_punctuation("?"), run_cpp(cli, "punct", "ar", "?"))
    for txt in ("مرحبا world", "ሰላም مرحبا", "Hello ሰላም", "Hello ሰላም كيف حالك 2026 😀🇪🇹", "2026 كيف حالك Hello"):
        check(f"dir.{txt}", detect_base_direction(txt).value, run_cpp(cli, "dir", txt))

    py_engine.close()
    if failures == 0:
        print(f"PYTHON <-> C++17 PARITY PASSED: {checks}/{checks} checks matched identically.")
        return 0
    print(f"PARITY FAILED: {failures}/{checks} mismatches.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
