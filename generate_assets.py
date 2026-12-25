#!/usr/bin/env python3
"""
Single-source-of-truth asset generator for LisanKey v1.1.0.

Generates:
  1. Verified Ethiopic Fidel, punctuation, and numeral tables (JSON)
  2. Language pack manifests, dictionaries, bigrams, abbreviations, and Arabizi maps (JSON)
  3. Keyboard layout descriptors (JSON, incl. numbers/symbols)
  4. Portable C++17 Fidel lookup header (core/cpp/src/fidel_table.hpp)
  5. Portable C++17 Full Engine Data header (core/cpp/src/engine_data.hpp)
  6. Browser-ready JS data bundle (platforms/web/data/bundled_data.js)

Every Ethiopic and Arabic code point is checked against Python's unicodedata database.
"""
from __future__ import annotations

import json
import unicodedata
from pathlib import Path

from lexicon_data import (
    AM_EXTRA_BIGRAMS,
    AM_EXTRA_ENTRIES,
    AR_EXTRA_BIGRAMS,
    AR_EXTRA_ENTRIES,
    EN_EXTRA_BIGRAMS,
    EN_EXTRA_WORDS,
)

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "core" / "data"
PACKS_DIR = DATA_DIR / "language_packs"
LAYOUTS_DIR = DATA_DIR / "layouts"
CPP_FIDEL_HEADER = ROOT / "core" / "cpp" / "src" / "fidel_table.hpp"
CPP_ENGINE_DATA_HEADER = ROOT / "core" / "cpp" / "src" / "engine_data.hpp"
WEB_BUNDLE = ROOT / "platforms" / "web" / "data" / "bundled_data.js"

VERSION = "1.3.0"

# Standard Amharic Fidel base rows: (base_codepoint, primary_latin_key, aliases, is_standard_amharic, priority)
FIDEL_FAMILIES = [
    (0x1200, "h",  ["hh"],        True,  1),  # ሀ - most common h
    (0x1208, "l",  [],            True,  1),  # ለ
    (0x1210, "H",  ["h", "hh"],   True,  2),  # ሐ (homophone h)
    (0x1218, "m",  [],            True,  1),  # መ
    (0x1220, "sz", ["s"],         True,  3),  # ሠ (homophone s)
    (0x1228, "r",  [],            True,  1),  # ረ
    (0x1230, "s",  [],            True,  1),  # ሰ - most common s
    (0x1238, "sh", ["x"],         True,  1),  # ሸ
    (0x1240, "q",  [],            True,  1),  # ቀ
    (0x1260, "b",  [],            True,  1),  # በ
    (0x1268, "v",  [],            True,  1),  # ቨ
    (0x1270, "t",  [],            True,  1),  # ተ
    (0x1278, "ch", ["c"],         True,  1),  # ቸ
    (0x1280, "hx", ["h", "kh"],   True,  3),  # ኀ (homophone h)
    (0x1290, "n",  [],            True,  1),  # ነ
    (0x1298, "ny", ["gn", "N"],   True,  1),  # ኘ
    (0x12A0, "a",  ["'"],         True,  1),  # አ (glottal a - primary vowel carrier)
    (0x12A8, "k",  [],            True,  1),  # ከ
    (0x12B8, "kh", ["K"],         True,  1),  # ኸ
    (0x12C8, "w",  [],            True,  1),  # ወ
    (0x12D0, "A",  ["a", "`"],    True,  2),  # ዐ (pharyngeal a - homophone)
    (0x12D8, "z",  [],            True,  1),  # ዘ
    (0x12E0, "zh", ["Z"],         True,  1),  # ዠ
    (0x12E8, "y",  [],            True,  1),  # የ
    (0x12F0, "d",  [],            True,  1),  # ደ
    (0x1300, "j",  [],            True,  1),  # ጀ
    (0x1308, "g",  [],            True,  1),  # ገ
    (0x1320, "T",  ["tt"],        True,  1),  # ጠ (ejective t)
    (0x1328, "C",  ["chh"],       True,  1),  # ጨ (ejective ch)
    (0x1330, "P",  ["pp"],        True,  1),  # ጰ (ejective p)
    (0x1338, "ts", ["S", "tz"],   True,  1),  # ጸ (primary ts)
    (0x1340, "tz", ["ts", "Ts"],  True,  2),  # ፀ (homophone ts)
    (0x1348, "f",  [],            True,  1),  # ፈ
    (0x1350, "p",  [],            True,  1),  # ፐ
]

ORDER_VOWELS = {
    0: ["e", "ä"],          # ግዕዝ (1st order)
    1: ["u"],               # ካዕብ (2nd order)
    2: ["i"],               # ሣልስ (3rd order)
    3: ["a"],               # ራብዕ (4th order)
    4: ["ie", "ee", "é"],   # ኃምስ (5th order)
    5: ["", "y"],           # ሳድስ (6th order)
    6: ["o"],               # ሳብዕ (7th order)
    7: ["wa", "ua"],        # ዲቃላ (labialized 8th slot where assigned)
}

# v1.1 fix: 'e' maps primarily to እ (offset 5) instead of አ (offset 0),
# improving out-of-vocabulary words like endew -> እንደው, esu -> እሱ, enameseginalehu -> እናመሰጊናለሁ.
# አ remains primary for 'a' (e.g., ameseginalehu -> አመሰግናለሁ, abeba -> አበባ).
VOWEL_CARRIER_LATIN = {
    0x12A0: {
        0: ["a"],            # አ (primary for 'a')
        1: ["u"],            # ኡ
        2: ["i"],            # ኢ
        3: ["aa", "a"],      # ኣ
        4: ["ie", "ee", "é"],# ኤ
        5: ["e", "i"],       # እ (primary for 'e')
        6: ["o"],            # ኦ
        7: ["ea"],           # ኧ
    },
    0x12D0: {
        0: ["a"],            # ዐ
        1: ["u"],            # ዑ
        2: ["i"],            # ዒ
        3: ["a", "aa"],      # ዓ
        4: ["ie", "ee"],     # ዔ
        5: ["e"],            # ዕ
        6: ["o"],            # ዖ
    },
}

LABIOVELAR_FAMILIES = [
    (0x1248, "qw", "q", 1),   # ቈ ቊ ቋ ቌ ቍ
    (0x1288, "hw", "h", 1),   # ኈ ኊ ኋ ኌ ኍ
    (0x12B0, "kw", "k", 1),   # ኰ ኲ ኳ ኴ ኵ
    (0x1310, "gw", "g", 1),   # ጐ ጒ ጓ ጔ ጕ
    (0x12C0, "khw", "kh", 2), # ዀ ዂ ዃ ዄ ዅ
]
LABIOVELAR_OFFSETS = [
    (0, "e",  ["ue", "we"]),
    (2, "i",  ["ui", "wi"]),
    (3, "a",  ["ua", "wa"]),
    (4, "ie", ["uie", "wie", "ee"]),
    (5, "",   ["u", "w"]),
]


def build_fidel_table() -> dict:
    families = []
    syllable_to_latin = {}
    latin_to_syllables = {}

    def register_mapping(latin: str, char: str, priority: int, order: int, base_key: str):
        if not latin:
            return
        latin_to_syllables.setdefault(latin, [])
        existing = [x for x in latin_to_syllables[latin] if x["char"] == char]
        if not existing:
            latin_to_syllables[latin].append({
                "char": char,
                "priority": priority,
                "order": order,
                "family": base_key,
            })

    for base_cp, key, aliases, is_std, priority in FIDEL_FAMILIES:
        forms = []
        for offset in range(8):
            cp = base_cp + offset
            ch = chr(cp)
            if unicodedata.category(ch) != "Lo":
                continue
            name = unicodedata.name(ch, "")
            if base_cp in VOWEL_CARRIER_LATIN:
                v_map = VOWEL_CARRIER_LATIN[base_cp]
                latin_opts = v_map.get(offset, [])
                default_lat = latin_opts[0] if latin_opts else ""
                if offset == 0:
                    syllable_to_latin[ch] = "a"
                elif offset == 5:
                    syllable_to_latin[ch] = "e"
                else:
                    syllable_to_latin[ch] = default_lat
                for l_idx, l_opt in enumerate(latin_opts):
                    if l_opt:
                        # Prefer offset 0 (አ) for 'a' over offset 3 (ኣ), and offset 5 (እ) for 'e'
                        opt_bonus = l_idx
                        if base_cp == 0x12A0 and l_opt == "a" and offset == 3:
                            opt_bonus += 1
                        if base_cp == 0x12A0 and l_opt == "i" and offset == 5:
                            opt_bonus += 1
                        register_mapping(l_opt, ch, priority + (0 if base_cp == 0x12A0 else 1) + opt_bonus, offset, key)
            else:
                vowels = ORDER_VOWELS[offset]
                default_lat = key + vowels[0]
                syllable_to_latin[ch] = default_lat
                for ck in [key] + aliases:
                    for v_idx, v in enumerate(vowels):
                        register_mapping(ck + v, ch, priority + (1 if ck != key else 0) + (1 if v_idx > 0 else 0), offset, key)
            forms.append({
                "order": offset + 1,
                "char": ch,
                "codepoint": f"U+{cp:04X}",
                "latin": syllable_to_latin.get(ch, ""),
                "unicode_name": name,
            })
        families.append({
            "base_char": chr(base_cp),
            "base_codepoint": f"U+{base_cp:04X}",
            "latin_key": key,
            "aliases": aliases,
            "standard_amharic": is_std,
            "priority": priority,
            "forms": forms,
        })

    labiovelars = []
    for base_cp, key, parent_key, priority in LABIOVELAR_FAMILIES:
        forms = []
        for offset, v_default, v_all in LABIOVELAR_OFFSETS:
            cp = base_cp + offset
            ch = chr(cp)
            if unicodedata.category(ch) != "Lo":
                continue
            lat = key + v_default
            syllable_to_latin[ch] = lat
            register_mapping(lat, ch, priority, offset, key)
            for v in v_all:
                register_mapping(parent_key + v, ch, priority + (0 if v in ("ua", "wa") else 1), offset, key)
                register_mapping(key + v, ch, priority + 1, offset, key)
            forms.append({
                "offset": offset,
                "char": ch,
                "codepoint": f"U+{cp:04X}",
                "latin": lat,
                "unicode_name": unicodedata.name(ch, ""),
            })
        labiovelars.append({
            "base_char": chr(base_cp),
            "base_codepoint": f"U+{base_cp:04X}",
            "latin_key": key,
            "parent_key": parent_key,
            "forms": forms,
        })

    for lat in latin_to_syllables:
        latin_to_syllables[lat].sort(key=lambda item: (item["priority"], item["order"]))

    punctuation = [
        {"char": chr(cp), "codepoint": f"U+{cp:04X}", "name": unicodedata.name(chr(cp)), "ascii_equiv": eq}
        for cp, eq in [
            (0x1361, " "),
            (0x1362, "."),
            (0x1363, ","),
            (0x1364, ";"),
            (0x1365, ":"),
            (0x1366, ":-"),
            (0x1367, "?"),
            (0x1368, "\n\n"),
        ]
    ]

    numerals = [
        {"char": chr(cp), "codepoint": f"U+{cp:04X}", "value": val, "name": unicodedata.name(chr(cp))}
        for cp, val in (
            [(0x1369 + i, i + 1) for i in range(9)]
            + [(0x1372 + i, (i + 1) * 10) for i in range(9)]
            + [(0x137B, 100), (0x137C, 10000)]
        )
    ]

    homophone_groups = {
        "h": ["ሀ", "ሐ", "ኀ"],
        "s": ["ሰ", "ሠ"],
        "a": ["አ", "ዐ"],
        "ts": ["ጸ", "ፀ"],
    }

    return {
        "meta": {
            "script": "Ethiopic",
            "unicode_range": "U+1200-U+137C",
            "version": VERSION,
            "generated_by": "tools/generate_assets.py",
        },
        "families": families,
        "labiovelars": labiovelars,
        "homophone_groups": homophone_groups,
        "punctuation": punctuation,
        "numerals": numerals,
        "syllable_to_latin": syllable_to_latin,
        "latin_to_syllables": latin_to_syllables,
    }


def build_language_packs(fidel_table: dict) -> dict:
    schema = {
        "$schema": "https://json-schema.org/draft/2020-12/schema",
        "$id": "https://lisankey.dev/schemas/language_pack.schema.json",
        "title": "LisanKey Language Pack Manifest",
        "type": "object",
        "required": ["id", "name", "native_name", "script", "direction", "version", "engine_mode", "offline_supported", "files"],
        "properties": {
            "id": {"type": "string", "pattern": "^[a-z]{2,3}(-[A-Za-z0-9]+)?$"},
            "name": {"type": "string"},
            "native_name": {"type": "string"},
            "script": {"type": "string"},
            "direction": {"enum": ["ltr", "rtl"]},
            "version": {"type": "string"},
            "engine_mode": {"type": "array", "items": {"enum": ["direct", "phonetic", "arabizi", "ime_composition"]}},
            "offline_supported": {"type": "boolean"},
            "min_core_version": {"type": "string"},
            "files": {"type": "object"},
        },
    }

    am_manifest = {
        "id": "am",
        "name": "Amharic",
        "native_name": "አማርኛ",
        "script": "Ethiopic",
        "direction": "ltr",
        "version": VERSION,
        "engine_mode": ["direct", "phonetic"],
        "offline_supported": True,
        "min_core_version": "1.0.0",
        "files": {
            "fidel_table": "fidel_table.json",
            "dictionary": "dictionary.json",
            "abbreviations": "abbreviations.json",
            "bigrams": "bigrams.json",
        },
    }

    am_dictionary = [
        # Greetings, politeness, core conversation
        {"word": "ሰላም", "freq": 1000, "roman": ["selam", "salam"], "gloss": "peace/hello"},
        {"word": "አመሰግናለሁ", "freq": 950, "roman": ["ameseginalehu", "amesegnalehu", "ameseginalew"], "gloss": "thank you (singular)"},
        {"word": "እናመሰግናለን", "freq": 920, "roman": ["enameseginalen", "enamseginalen", "enameseginalehu"], "gloss": "thank you (plural/formal)"},
        {"word": "እንደምን", "freq": 900, "roman": ["endemin", "endemine"], "gloss": "how"},
        {"word": "ደህና", "freq": 880, "roman": ["dehena", "dehna"], "gloss": "well/fine"},
        {"word": "ነህ", "freq": 850, "roman": ["neh"], "gloss": "you are (m)"},
        {"word": "ነሽ", "freq": 840, "roman": ["nesh"], "gloss": "you are (f)"},
        {"word": "ነዎት", "freq": 780, "roman": ["newot"], "gloss": "you are (polite)"},
        {"word": "ነኝ", "freq": 860, "roman": ["negn", "neny"], "gloss": "I am"},
        {"word": "ነው", "freq": 980, "roman": ["new"], "gloss": "is"},
        {"word": "ናቸው", "freq": 830, "roman": ["nachew", "nacew"], "gloss": "they are"},
        {"word": "እባክህ", "freq": 760, "roman": ["ebakih", "ebakeh"], "gloss": "please (m)"},
        {"word": "እባክሽ", "freq": 755, "roman": ["ebakish"], "gloss": "please (f)"},
        {"word": "እባክዎ", "freq": 770, "roman": ["ebakwo", "ebakihwo"], "gloss": "please (polite)"},
        {"word": "ይቅርታ", "freq": 870, "roman": ["yikirta", "yiqirta", "yekirta"], "gloss": "sorry/excuse me"},
        {"word": "እሺ", "freq": 910, "roman": ["eshi", "ishi"], "gloss": "okay"},
        {"word": "አዎ", "freq": 930, "roman": ["awo"], "gloss": "yes"},
        {"word": "አይ", "freq": 890, "roman": ["ay"], "gloss": "no"},
        {"word": "አይደለም", "freq": 810, "roman": ["aydelem"], "gloss": "is not"},
        {"word": "ቻው", "freq": 740, "roman": ["chaw", "ciao"], "gloss": "bye"},
        {"word": "ደህና ሁን", "freq": 680, "roman": ["dehna hun"], "gloss": "goodbye (m)"},
        {"word": "እንኳን", "freq": 800, "roman": ["enkwan", "enkuan"], "gloss": "welcome/congrats"},
        {"word": "ደህና መጣህ", "freq": 650, "roman": ["dehna metah"], "gloss": "welcome (m)"},
        {"word": "ደህና መጣሽ", "freq": 645, "roman": ["dehna metash"], "gloss": "welcome (f)"},
        {"word": "እንደምን አደርክ", "freq": 630, "roman": ["endemin aderk"], "gloss": "good morning (m)"},
        {"word": "እንደምን አደርሽ", "freq": 625, "roman": ["endemin adersh"], "gloss": "good morning (f)"},
        {"word": "እንደምን ዋልክ", "freq": 620, "roman": ["endemin walk"], "gloss": "good afternoon (m)"},
        {"word": "እንደምን አመሸህ", "freq": 610, "roman": ["endemin amesheh"], "gloss": "good evening (m)"},
        {"word": "ጤና", "freq": 830, "roman": ["tena", "Tena"], "gloss": "health"},
        {"word": "ይስጥልኝ", "freq": 790, "roman": ["yistilign", "yistiliny"], "gloss": "may (God) give for me"},
        {"word": "በጣም", "freq": 940, "roman": ["betam", "beTam"], "gloss": "very"},
        {"word": "ጥሩ", "freq": 890, "roman": ["tiru", "Tiru", "teru"], "gloss": "good"},
        {"word": "መልካም", "freq": 840, "roman": ["melkam"], "gloss": "good/blessed"},
        # Places, people, culture, everyday nouns
        {"word": "ኢትዮጵያ", "freq": 970, "roman": ["ethiopia", "ityopia", "ityopya"], "gloss": "Ethiopia"},
        {"word": "አዲስ", "freq": 910, "roman": ["addis", "adis"], "gloss": "new"},
        {"word": "አበባ", "freq": 870, "roman": ["abeba", "ababa"], "gloss": "flower"},
        {"word": "መቀሌ", "freq": 730, "roman": ["mekele", "mekelle"], "gloss": "Mekelle"},
        {"word": "ጎንደር", "freq": 740, "roman": ["gondar", "gonder"], "gloss": "Gondar"},
        {"word": "ሐዋሳ", "freq": 735, "roman": ["hawassa", "hawasa"], "gloss": "Hawassa"},
        {"word": "ሀዋሳ", "freq": 725, "roman": ["hawassa", "hawasa"], "gloss": "Hawassa (alt spelling)"},
        {"word": "ባህርዳር", "freq": 720, "roman": ["bahirdar"], "gloss": "Bahir Dar"},
        {"word": "ድሬዳዋ", "freq": 715, "roman": ["diredawa"], "gloss": "Dire Dawa"},
        {"word": "አማርኛ", "freq": 920, "roman": ["amarigna", "amaregna", "amharic", "amarinya"], "gloss": "Amharic"},
        {"word": "እንግሊዝኛ", "freq": 780, "roman": ["englizigna", "englizegna", "inglizigna"], "gloss": "English"},
        {"word": "አረብኛ", "freq": 760, "roman": ["arebigna", "arebegna"], "gloss": "Arabic"},
        {"word": "ፍቅር", "freq": 860, "roman": ["fiker", "fikir", "fiqr"], "gloss": "love"},
        {"word": "ቤት", "freq": 875, "roman": ["bet", "biet"], "gloss": "house"},
        {"word": "ሰው", "freq": 885, "roman": ["sew"], "gloss": "person"},
        {"word": "ጊዜ", "freq": 855, "roman": ["gize", "gizie"], "gloss": "time"},
        {"word": "ቀን", "freq": 845, "roman": ["qen", "ken", "qan"], "gloss": "day"},
        {"word": "ዛሬ", "freq": 880, "roman": ["zare", "zarie"], "gloss": "today"},
        {"word": "ነገ", "freq": 830, "roman": ["nege"], "gloss": "tomorrow"},
        {"word": "ትናንት", "freq": 770, "roman": ["tinant", "tenant"], "gloss": "yesterday"},
        {"word": "አሁን", "freq": 890, "roman": ["ahun"], "gloss": "now"},
        {"word": "ቡና", "freq": 820, "roman": ["buna", "bunna"], "gloss": "coffee"},
        {"word": "ውሃ", "freq": 810, "roman": ["wuha", "weha"], "gloss": "water"},
        {"word": "እንጀራ", "freq": 790, "roman": ["injera", "enjera"], "gloss": "injera"},
        {"word": "ሥራ", "freq": 780, "roman": ["sira", "sera"], "gloss": "work (traditional orthography)"},
        {"word": "ስራ", "freq": 870, "roman": ["sira", "sera"], "gloss": "work"},
        {"word": "ትምህርት", "freq": 810, "roman": ["timhirt", "temhert", "timihirt"], "gloss": "education"},
        {"word": "መጽሐፍ", "freq": 780, "roman": ["metshaf", "metsahaf", "meshaf"], "gloss": "book"},
        {"word": "ስም", "freq": 840, "roman": ["sim", "sem"], "gloss": "name"},
        {"word": "ስሜ", "freq": 790, "roman": ["sime", "semie", "simee"], "gloss": "my name"},
        {"word": "ሀገር", "freq": 820, "roman": ["hager"], "gloss": "country"},
        {"word": "ሐገር", "freq": 710, "roman": ["hager"], "gloss": "country (alt spelling)"},
        {"word": "ዓለም", "freq": 790, "roman": ["alem", "Alem"], "gloss": "world"},
        {"word": "አለም", "freq": 810, "roman": ["alem"], "gloss": "world (common spelling)"},
        {"word": "ጸሐይ", "freq": 720, "roman": ["tsehaye", "tsehay", "sehay"], "gloss": "sun"},
        {"word": "ፀሐይ", "freq": 690, "roman": ["tsehaye", "tsehay"], "gloss": "sun (alt spelling)"},
        {"word": "በላ", "freq": 740, "roman": ["bela"], "gloss": "he ate"},
        {"word": "ብላ", "freq": 700, "roman": ["bila", "bela"], "gloss": "eat! (m)"},
        {"word": "መጣ", "freq": 790, "roman": ["meta", "meTa"], "gloss": "he came"},
        {"word": "ሄደ", "freq": 775, "roman": ["hede", "hiede"], "gloss": "he went"},
        {"word": "ፈለገ", "freq": 740, "roman": ["felege"], "gloss": "he wanted"},
        {"word": "እፈልጋለሁ", "freq": 795, "roman": ["efeligalehu", "efeligalew"], "gloss": "I want"},
        {"word": "እወድሃለሁ", "freq": 730, "roman": ["ewedihalehu", "ewedhalehu"], "gloss": "I love you (m)"},
        {"word": "እወድሻለሁ", "freq": 730, "roman": ["ewedishalehu", "ewedshalehu"], "gloss": "I love you (f)"},
        {"word": "እኔ", "freq": 890, "roman": ["ene", "enie"], "gloss": "I"},
        {"word": "አንተ", "freq": 820, "roman": ["ante"], "gloss": "you (m)"},
        {"word": "አንቺ", "freq": 815, "roman": ["anchi", "anci"], "gloss": "you (f)"},
        {"word": "እኛ", "freq": 830, "roman": ["egna", "enya"], "gloss": "we"},
        {"word": "እሱ", "freq": 810, "roman": ["esu", "isu"], "gloss": "he"},
        {"word": "እሷ", "freq": 805, "roman": ["eswa", "iswa", "esua"], "gloss": "she"},
        {"word": "እነሱ", "freq": 795, "roman": ["enesu"], "gloss": "they"},
        {"word": "የኔ", "freq": 810, "roman": ["yene", "yenie"], "gloss": "mine"},
        {"word": "ምን", "freq": 890, "roman": ["min", "men"], "gloss": "what"},
        {"word": "የት", "freq": 850, "roman": ["yet", "yiet"], "gloss": "where"},
        {"word": "መቼ", "freq": 800, "roman": ["meche", "mechie"], "gloss": "when"},
        {"word": "ለምን", "freq": 840, "roman": ["lemin", "lemen"], "gloss": "why"},
        {"word": "ማን", "freq": 830, "roman": ["man"], "gloss": "who"},
        {"word": "እንዴት", "freq": 870, "roman": ["endet", "endiet"], "gloss": "how"},
        {"word": "ስንት", "freq": 820, "roman": ["sint", "sent"], "gloss": "how much/many"},
        {"word": "ቁልፍ", "freq": 700, "roman": ["qulf", "kulf"], "gloss": "key"},
        {"word": "ሰሌዳ", "freq": 690, "roman": ["seleda", "selieda"], "gloss": "board"},
        {"word": "ልሳን", "freq": 720, "roman": ["lisan"], "gloss": "tongue/language"},
        {"word": "ቋንቋ", "freq": 820, "roman": ["qwanqwa", "kuankua", "quanqua"], "gloss": "language"},
        {"word": "ኮምፒውተር", "freq": 760, "roman": ["kompiwter", "computer"], "gloss": "computer"},
        {"word": "ስልክ", "freq": 830, "roman": ["silk", "selk"], "gloss": "phone"},
        {"word": "ኢንተርኔት", "freq": 750, "roman": ["internet", "interniet"], "gloss": "internet"},
        {"word": "መልዕክት", "freq": 770, "roman": ["melikt", "melekt"], "gloss": "message"},
        {"word": "ደብዳቤ", "freq": 700, "roman": ["debdabe", "debdabie"], "gloss": "letter"},
        {"word": "ጓደኛ", "freq": 800, "roman": ["gwadegna", "guadenya"], "gloss": "friend"},
        {"word": "ቤተሰብ", "freq": 790, "roman": ["beteseb", "bieteseb"], "gloss": "family"},
        {"word": "እናት", "freq": 795, "roman": ["enat"], "gloss": "mother"},
        {"word": "አባት", "freq": 795, "roman": ["abat"], "gloss": "father"},
        {"word": "ወንድም", "freq": 760, "roman": ["wendim"], "gloss": "brother"},
        {"word": "እህት", "freq": 760, "roman": ["ehit"], "gloss": "sister"},
        {"word": "ልጅ", "freq": 805, "roman": ["lij", "leg"], "gloss": "child"},
        {"word": "ገንዘብ", "freq": 790, "roman": ["genzeb"], "gloss": "money"},
        {"word": "ብር", "freq": 830, "roman": ["birr", "bir"], "gloss": "birr"},
        {"word": "መንገድ", "freq": 770, "roman": ["menged"], "gloss": "road/way"},
        {"word": "ከተማ", "freq": 780, "roman": ["ketema"], "gloss": "city"},
        {"word": "መኪና", "freq": 770, "roman": ["mekina"], "gloss": "car"},
        {"word": "ጽሕፈት", "freq": 680, "roman": ["tsihfet", "tsehfet"], "gloss": "writing"},
        {"word": "ፅሕፈት", "freq": 650, "roman": ["tsihfet"], "gloss": "writing (alt)"},
        {"word": "በቃ", "freq": 800, "roman": ["beqa", "beka"], "gloss": "enough"},
        {"word": "ችግር", "freq": 830, "roman": ["chigir", "cheger"], "gloss": "problem"},
        {"word": "የለም", "freq": 860, "roman": ["yelem"], "gloss": "there is not"},
        {"word": "አለ", "freq": 890, "roman": ["ale"], "gloss": "there is"},
        {"word": "ሁሉ", "freq": 820, "roman": ["hulu"], "gloss": "all"},
        {"word": "ጋር", "freq": 815, "roman": ["gar"], "gloss": "with"},
        {"word": "ላይ", "freq": 845, "roman": ["lay"], "gloss": "on/above"},
        {"word": "ውስጥ", "freq": 825, "roman": ["wist", "wesT"], "gloss": "inside"},
        {"word": "ወደ", "freq": 840, "roman": ["wede"], "gloss": "to/towards"},
        {"word": "ከ", "freq": 860, "roman": ["ke"], "gloss": "from"},
        {"word": "በ", "freq": 870, "roman": ["be"], "gloss": "in/by"},
        {"word": "የ", "freq": 900, "roman": ["ye"], "gloss": "of"},
        {"word": "ለ", "freq": 865, "roman": ["le"], "gloss": "for/to"},
        {"word": "ሰዓት", "freq": 800, "roman": ["seat", "saat"], "gloss": "hour/time"},
        {"word": "ዓመት", "freq": 810, "roman": ["amet", "Amet"], "gloss": "year"},
        {"word": "ወር", "freq": 775, "roman": ["wer"], "gloss": "month"},
        {"word": "ሳምንት", "freq": 765, "roman": ["samint", "samnt"], "gloss": "week"},
        {"word": "ምግብ", "freq": 785, "roman": ["migib", "megib"], "gloss": "food"},
        {"word": "ሻይ", "freq": 760, "roman": ["shay"], "gloss": "tea"},
        {"word": "መረጃ", "freq": 750, "roman": ["mereja"], "gloss": "information"},
        {"word": "ትክክል", "freq": 790, "roman": ["tikikil", "tekekel"], "gloss": "correct"},
        {"word": "ቀላል", "freq": 745, "roman": ["qelal", "kelal"], "gloss": "easy"},
        {"word": "አዲስ ዓመት", "freq": 710, "roman": ["addis amet"], "gloss": "New Year"},
    ]

    am_abbreviations = [
        {"abbr": "ዓ.ም.", "expansion": "ዓመተ ምሕረት", "gloss": "Ethiopian Calendar year (A.M.)"},
        {"abbr": "ዓ.ዓ.", "expansion": "ዓመተ ዓለም", "gloss": "Before Common Era / Year of the World"},
        {"abbr": "ዶ/ር", "expansion": "ዶክተር", "gloss": "Doctor"},
        {"abbr": "ፕ/ር", "expansion": "ፕሮፌሰር", "gloss": "Professor"},
        {"abbr": "ወ/ሮ", "expansion": "ወይዘሮ", "gloss": "Mrs."},
        {"abbr": "ወ/ሪት", "expansion": "ወይዘሪት", "gloss": "Miss / Ms."},
        {"abbr": "አቶ", "expansion": "አቶ", "gloss": "Mr."},
        {"abbr": "ኢ/ያ", "expansion": "ኢትዮጵያ", "gloss": "Ethiopia"},
        {"abbr": "አ/አ", "expansion": "አዲስ አበባ", "gloss": "Addis Ababa"},
        {"abbr": "ወዘተ", "expansion": "ወዘተረፈ", "gloss": "etc."},
        {"abbr": "ት/ቤት", "expansion": "ትምህርት ቤት", "gloss": "School"},
        {"abbr": "መ/ር", "expansion": "መምህር", "gloss": "Teacher"},
        {"abbr": "ጽ/ቤት", "expansion": "ጽሕፈት ቤት", "gloss": "Office"},
        {"abbr": "ም/ቤት", "expansion": "ምክር ቤት", "gloss": "Council / Parliament"},
        {"abbr": "ክ/ከተማ", "expansion": "ክፍለ ከተማ", "gloss": "Sub-city"},
        {"abbr": "ቁ.", "expansion": "ቁጥር", "gloss": "Number"},
        {"abbr": "ገጽ", "expansion": "ገጽ", "gloss": "Page"},
        {"abbr": "ኪ.ሜ.", "expansion": "ኪሎ ሜትር", "gloss": "Kilometer"},
        {"abbr": "ብ/ር", "expansion": "ብር", "gloss": "Birr"},
        {"abbr": "ጠ/ሚ", "expansion": "ጠቅላይ ሚኒስትር", "gloss": "Prime Minister"},
    ]

    am_bigrams = {
        "ሰላም": ["ነው", "እንደምን", "ለሁሉም", "ይሁን"],
        "እንደምን": ["ነህ", "ነሽ", "ነዎት", "አደርክ", "ዋልክ", "አመሸህ"],
        "ደህና": ["ነኝ", "ነህ", "ነሽ", "ሁን", "መጣህ"],
        "በጣም": ["ጥሩ", "አመሰግናለሁ", "እናመሰግናለን", "ደስ"],
        "አዲስ": ["አበባ", "ዓመት", "ቀን", "መልዕክት"],
        "ችግር": ["የለም"],
        "መልካም": ["ቀን", "ምሽት", "ስራ", "ዓመት"],
        "ስሜ": ["ነው"],
        "ኢትዮጵያ": ["ውስጥ", "ናቸው", "ለዘላለም"],
        "አመሰግናለሁ": ["በጣም", "ጓደኛዬ"],
        "እናመሰግናለን": ["በጣም"],
        "ይቅርታ": ["በጣም", "እባክህ", "እባክዎ"],
        "ዛሬ": ["ቀን", "ስራ", "ጥሩ"],
        "እባክህ": ["ይቅርታ"],
        "ጤና": ["ይስጥልኝ"],
    }

    en_manifest = {
        "id": "en",
        "name": "English",
        "native_name": "English",
        "script": "Latin",
        "direction": "ltr",
        "version": VERSION,
        "engine_mode": ["direct"],
        "offline_supported": True,
        "min_core_version": "1.0.0",
        "files": {
            "dictionary": "dictionary.json",
            "bigrams": "bigrams.json",
        },
    }

    en_words_ranked = [
        "the","be","to","of","and","a","in","that","have","I","it","for","not","on","with","he","as","you","do","at",
        "this","but","his","by","from","they","we","say","her","she","or","an","will","my","one","all","would","there",
        "their","what","so","up","out","if","about","who","get","which","go","me","when","make","can","like","time",
        "no","just","him","know","take","people","into","year","your","good","some","could","them","see","other","than",
        "then","now","look","only","come","its","over","think","also","back","after","use","two","how","our","work",
        "first","well","way","even","new","want","because","any","these","give","day","most","us","hello","hi","hey",
        "thanks","thank","please","sorry","welcome","morning","afternoon","evening","night","today","tomorrow","yesterday",
        "great","awesome","happy","love","friend","family","home","house","phone","message","email","text","keyboard",
        "language","languages","multilingual","amharic","english","arabic","ethiopia","addis","ababa","world","peace",
        "help","need","yes","okay","sure","maybe","appreciate","understand","question","answer","meeting","schedule",
        "project","software","android","ios","windows","macos","linux","web","offline","privacy","security","smart","fast",
        "accurate","typing","translate","transliteration","dictionary","suggestion","prediction","autocorrect","update",
        "settings","theme","dark","light","custom","layout","script","unicode","right","left","direction","voice","search",
        "send","save","delete","share","copy","paste","open","close","start","stop","done","ready","running","working",
        "beautiful","wonderful","amazing","important","different","together","always","never","sometimes","really","very",
        "much","many","more","less","better","best","water","coffee","tea","food","book","music","travel","airport","city",
        "country","number","date","money","price","free","team","code","github","commit","branch","release","version","test",
        "build","review","document","guide","device","mobile","desktop","native","engine","system","input","cursor","error",
        "issue","feature","design","button","screen","panel","emoji","symbol","height","speed","memory","check","verify",
        "don't","can't","won't","I'm","you're","we're","they're","it's","that's","didn't",
        "doesn't","isn't","aren't","wasn't","weren't","haven't","hasn't","wouldn't","couldn't","shouldn't","let's","I'll","we'll",
    ]
    seen_en = set()
    en_dictionary = []
    for idx, w in enumerate(en_words_ranked):
        if w.lower() in seen_en:
            continue
        seen_en.add(w.lower())
        en_dictionary.append({"word": w, "freq": max(100, 1000 - idx * 3)})

    en_bigrams = {
        "thank": ["you", "god", "everyone"],
        "thanks": ["for", "a", "so"],
        "good": ["morning", "afternoon", "evening", "night", "job", "idea"],
        "how": ["are", "is", "do", "can", "about"],
        "are": ["you", "we", "they"],
        "i": ["am", "have", "will", "would", "can", "think", "love"],
        "i'm": ["going", "good", "here", "sorry", "happy"],
        "please": ["let", "send", "help", "check"],
        "let": ["me", "us"],
        "see": ["you", "the"],
        "talk": ["to", "soon"],
        "looking": ["forward"],
        "on": ["my", "the", "time"],
        "in": ["the", "addis", "ethiopia"],
        "addis": ["ababa"],
        "no": ["problem", "worries"],
        "happy": ["birthday", "new"],
        "multilingual": ["keyboard", "communication"],
    }

    ar_manifest = {
        "id": "ar",
        "name": "Arabic",
        "native_name": "العربية",
        "script": "Arabic",
        "direction": "rtl",
        "version": VERSION,
        "engine_mode": ["direct", "arabizi"],
        "offline_supported": True,
        "min_core_version": "1.0.0",
        "files": {
            "dictionary": "dictionary.json",
            "arabizi_map": "arabizi_map.json",
            "bigrams": "bigrams.json",
        },
    }

    ar_dictionary = [
        {"word": "السلام", "voweled": "السَّلَام", "freq": 1000, "arabizi": ["salam", "elsalam", "alsalam"], "gloss": "peace"},
        {"word": "عليكم", "voweled": "عَلَيْكُم", "freq": 980, "arabizi": ["3alaykum", "alaykum", "3alekum"], "gloss": "upon you"},
        {"word": "مرحبا", "voweled": "مَرْحَبًا", "freq": 970, "arabizi": ["mar7aba", "marhaba"], "gloss": "hello"},
        {"word": "أهلا", "voweled": "أَهْلًا", "freq": 940, "arabizi": ["ahlan", "ahla"], "gloss": "welcome"},
        {"word": "شكرا", "voweled": "شُكْرًا", "freq": 960, "arabizi": ["shukran", "shokran", "shkrn"], "gloss": "thank you"},
        {"word": "عفوا", "voweled": "عَفْوًا", "freq": 880, "arabizi": ["3afwan", "afwan"], "gloss": "you're welcome/excuse me"},
        {"word": "كيف", "voweled": "كَيْفَ", "freq": 920, "arabizi": ["kayf", "keif", "kef"], "gloss": "how"},
        {"word": "حالك", "voweled": "حَالُكَ", "freq": 900, "arabizi": ["7alak", "halak", "7alek"], "gloss": "your condition"},
        {"word": "بخير", "voweled": "بِخَيْرٍ", "freq": 890, "arabizi": ["bikhair", "b5eir", "be5eir", "bikheir"], "gloss": "well/fine"},
        {"word": "الحمد", "voweled": "الْحَمْدُ", "freq": 930, "arabizi": ["al7amd", "el7amd", "alhamd"], "gloss": "praise"},
        {"word": "لله", "voweled": "لِلَّهِ", "freq": 930, "arabizi": ["lillah", "lellah"], "gloss": "to God"},
        {"word": "نعم", "voweled": "نَعَمْ", "freq": 910, "arabizi": ["na3am", "naam"], "gloss": "yes"},
        {"word": "لا", "voweled": "لَا", "freq": 920, "arabizi": ["la", "laa"], "gloss": "no"},
        {"word": "من", "voweled": "مِنْ", "freq": 950, "arabizi": ["min", "men"], "gloss": "from/who"},
        {"word": "فضلك", "voweled": "فَضْلِكَ", "freq": 870, "arabizi": ["fadlak", "fadlek"], "gloss": "your favor (please)"},
        {"word": "آسف", "voweled": "آسِف", "freq": 840, "arabizi": ["asif", "asef", "2asif"], "gloss": "sorry"},
        {"word": "صباح", "voweled": "صَبَاح", "freq": 895, "arabizi": ["sabah", "saba7", "9aba7"], "gloss": "morning"},
        {"word": "الخير", "voweled": "الْخَيْر", "freq": 905, "arabizi": ["alkhair", "el5eir", "elkheir", "alkheir"], "gloss": "the good"},
        {"word": "مساء", "voweled": "مَسَاء", "freq": 885, "arabizi": ["masa", "masa2", "masaa"], "gloss": "evening"},
        {"word": "النور", "voweled": "النُّور", "freq": 870, "arabizi": ["alnoor", "elnour", "annoor"], "gloss": "the light"},
        {"word": "تصبح", "voweled": "تُصْبِح", "freq": 780, "arabizi": ["tisba7", "tesba7"], "gloss": "wake up / good night"},
        {"word": "على", "voweled": "عَلَى", "freq": 940, "arabizi": ["3ala", "ala"], "gloss": "on/upon"},
        {"word": "خير", "voweled": "خَيْر", "freq": 880, "arabizi": ["khair", "5eir", "kheir"], "gloss": "good"},
        {"word": "حبيبي", "voweled": "حَبِيبِي", "freq": 820, "arabizi": ["7abibi", "habibi"], "gloss": "my dear"},
        {"word": "صديقي", "voweled": "صَدِيقِي", "freq": 810, "arabizi": ["sadiqi", "9adi8i", "sadeqi"], "gloss": "my friend"},
        {"word": "عربي", "voweled": "عَرَبِيّ", "freq": 860, "arabizi": ["3arabi", "arabi"], "gloss": "Arabic/Arab"},
        {"word": "العربية", "voweled": "الْعَرَبِيَّة", "freq": 875, "arabizi": ["alarabiya", "el3arabiya", "al3arabia"], "gloss": "the Arabic language"},
        {"word": "إثيوبيا", "voweled": "إِثْيُوبْيَا", "freq": 830, "arabizi": ["ethiopia", "ithiopia"], "gloss": "Ethiopia"},
        {"word": "أديس", "voweled": "أَدِيس", "freq": 770, "arabizi": ["addis", "adis"], "gloss": "Addis"},
        {"word": "أبابا", "voweled": "أَبَابَا", "freq": 765, "arabizi": ["ababa"], "gloss": "Ababa"},
        {"word": "الأمهرية", "voweled": "الْأَمْهَرِيَّة", "freq": 760, "arabizi": ["alamhariya", "amharic"], "gloss": "Amharic"},
        {"word": "الإنجليزية", "voweled": "الْإِنْجِلِيزِيَّة", "freq": 780, "arabizi": ["english", "ingliziya"], "gloss": "English"},
        {"word": "لغة", "voweled": "لُغَة", "freq": 820, "arabizi": ["lugha", "lo8a", "luga"], "gloss": "language"},
        {"word": "لسان", "voweled": "لِسَان", "freq": 750, "arabizi": ["lisan"], "gloss": "tongue/language"},
        {"word": "لوحة", "voweled": "لَوْحَة", "freq": 760, "arabizi": ["law7a", "lawha"], "gloss": "board"},
        {"word": "مفاتيح", "voweled": "مَفَاتِيح", "freq": 740, "arabizi": ["mafati7", "mafatih"], "gloss": "keys"},
        {"word": "ذكية", "voweled": "ذَكِيَّة", "freq": 730, "arabizi": ["thakiya", "zakiya"], "gloss": "smart"},
        {"word": "اليوم", "voweled": "الْيَوْم", "freq": 860, "arabizi": ["alyawm", "elyoum"], "gloss": "today"},
        {"word": "غدا", "voweled": "غَدًا", "freq": 820, "arabizi": ["ghadan", "3'adan"], "gloss": "tomorrow"},
        {"word": "أمس", "voweled": "أَمْس", "freq": 790, "arabizi": ["ams"], "gloss": "yesterday"},
        {"word": "الآن", "voweled": "الْآن", "freq": 850, "arabizi": ["alan", "al2an"], "gloss": "now"},
        {"word": "جميل", "voweled": "جَمِيل", "freq": 830, "arabizi": ["jamil", "gamil", "jameel"], "gloss": "beautiful"},
        {"word": "جدا", "voweled": "جِدًّا", "freq": 870, "arabizi": ["jiddan", "jeddan", "jdn"], "gloss": "very"},
        {"word": "ممتاز", "voweled": "مُمْتَاز", "freq": 810, "arabizi": ["mumtaz", "momtaz"], "gloss": "excellent"},
        {"word": "إن", "voweled": "إِنْ", "freq": 890, "arabizi": ["in"], "gloss": "if"},
        {"word": "شاء", "voweled": "شَاءَ", "freq": 880, "arabizi": ["sha", "sha2"], "gloss": "willed"},
        {"word": "الله", "voweled": "اللَّه", "freq": 950, "arabizi": ["allah"], "gloss": "God"},
        {"word": "أحبك", "voweled": "أُحِبُّكَ", "freq": 800, "arabizi": ["u7ibuk", "a7ebak", "ba7ebak"], "gloss": "I love you"},
        {"word": "بيت", "voweled": "بَيْت", "freq": 815, "arabizi": ["bait", "beit", "bet"], "gloss": "house"},
        {"word": "ماء", "voweled": "مَاء", "freq": 810, "arabizi": ["ma2", "maa"], "gloss": "water"},
        {"word": "قهوة", "voweled": "قَهْوَة", "freq": 800, "arabizi": ["qahwa", "8ahwa", "ahwa"], "gloss": "coffee"},
        {"word": "كتاب", "voweled": "كِتَاب", "freq": 790, "arabizi": ["kitab", "ketab"], "gloss": "book"},
        {"word": "عمل", "voweled": "عَمَل", "freq": 825, "arabizi": ["3amal", "amal"], "gloss": "work"},
        {"word": "وقت", "voweled": "وَقْت", "freq": 820, "arabizi": ["waqt", "wa8t", "waet"], "gloss": "time"},
        {"word": "يوم", "voweled": "يَوْم", "freq": 840, "arabizi": ["yawm", "youm"], "gloss": "day"},
        {"word": "سعيد", "voweled": "سَعِيد", "freq": 815, "arabizi": ["sa3id", "saeed", "said"], "gloss": "happy"},
        {"word": "رسالة", "voweled": "رِسَالَة", "freq": 780, "arabizi": ["risala", "resala"], "gloss": "message"},
        {"word": "خصوصية", "voweled": "خُصُوصِيَّة", "freq": 730, "arabizi": ["khususiya", "5ososiya"], "gloss": "privacy"},
        {"word": "أمان", "voweled": "أَمَان", "freq": 750, "arabizi": ["aman"], "gloss": "security/safety"},
        {"word": "في", "voweled": "فِي", "freq": 960, "arabizi": ["fi", "fe"], "gloss": "in"},
        {"word": "مع", "voweled": "مَعَ", "freq": 890, "arabizi": ["ma3", "ma3a"], "gloss": "with"},
        {"word": "إلى", "voweled": "إِلَى", "freq": 900, "arabizi": ["ila", "ela"], "gloss": "to"},
        {"word": "هذا", "voweled": "هَذَا", "freq": 910, "arabizi": ["hatha", "haza"], "gloss": "this (m)"},
        {"word": "هذه", "voweled": "هَذِهِ", "freq": 900, "arabizi": ["hathihi", "hazi"], "gloss": "this (f)"},
        {"word": "أنا", "voweled": "أَنَا", "freq": 930, "arabizi": ["ana"], "gloss": "I"},
        {"word": "أنت", "voweled": "أَنْتَ", "freq": 890, "arabizi": ["anta", "enta"], "gloss": "you"},
        {"word": "نحن", "voweled": "نَحْنُ", "freq": 870, "arabizi": ["na7nu", "na7n"], "gloss": "we"},
        {"word": "ما", "voweled": "مَا", "freq": 915, "arabizi": ["ma"], "gloss": "what/not"},
        {"word": "أين", "voweled": "أَيْنَ", "freq": 850, "arabizi": ["ayna", "aina"], "gloss": "where"},
        {"word": "متى", "voweled": "مَتَى", "freq": 840, "arabizi": ["mata"], "gloss": "when"},
        {"word": "لماذا", "voweled": "لِمَاذَا", "freq": 830, "arabizi": ["limatha", "limaza"], "gloss": "why"},
        {"word": "تمام", "voweled": "تَمَام", "freq": 860, "arabizi": ["tamam"], "gloss": "okay/great"},
        {"word": "سلام", "voweled": "سَلَام", "freq": 920, "arabizi": ["salam"], "gloss": "peace/hi"},
        {"word": "أدب", "voweled": "أَدَب", "freq": 720, "arabizi": ["adab"], "gloss": "literature"},
        {"word": "هاتف", "voweled": "هَاتِف", "freq": 790, "arabizi": ["hatif"], "gloss": "phone"},
        {"word": "تطبيق", "voweled": "تَطْبِيق", "freq": 800, "arabizi": ["tatbiq", "ta6bi8"], "gloss": "application"},
        {"word": "جديد", "voweled": "جَدِيد", "freq": 820, "arabizi": ["jadid", "gdeed"], "gloss": "new"},
        {"word": "جيد", "voweled": "جَيِّد", "freq": 830, "arabizi": ["jayyid", "jayid"], "gloss": "good"},
        {"word": "ممكن", "voweled": "مُمْكِن", "freq": 815, "arabizi": ["mumkin", "momken"], "gloss": "possible/may I"},
    ]

    arabizi_map = {
        "multi": {
            "sh": ["ش"],
            "ch": ["تش", "ش"],
            "kh": ["خ"],
            "gh": ["غ"],
            "th": ["ث", "ذ"],
            "dh": ["ذ", "ض"],
            "3'": ["غ"],
            "7'": ["خ"],
            "6'": ["ظ"],
            "9'": ["ض"],
            "aa": ["ا", "آ"],
            "ee": ["ي"],
            "oo": ["و"],
            "ou": ["و"],
        },
        "single": {
            "2": ["ء", "أ", "ئ", "ؤ"],
            "3": ["ع"],
            "5": ["خ"],
            "6": ["ط"],
            "7": ["ح"],
            "8": ["ق", "غ"],
            "9": ["ص"],
            "a": ["ا", "أ", "ع"],
            "b": ["ب"],
            "c": ["ك", "س"],
            "d": ["د", "ض"],
            "e": ["ي", "ا", "ع"],
            "f": ["ف"],
            "g": ["ج", "غ"],
            "h": ["ه", "ح"],
            "i": ["ي", "إ"],
            "j": ["ج"],
            "k": ["ك", "ق"],
            "l": ["ل"],
            "m": ["م"],
            "n": ["ن"],
            "o": ["و"],
            "p": ["ب", "پ"],
            "q": ["ق"],
            "r": ["ر"],
            "s": ["س", "ص", "ث"],
            "t": ["ت", "ط", "ة"],
            "u": ["و"],
            "v": ["ف", "ڤ"],
            "w": ["و"],
            "x": ["كس"],
            "y": ["ي"],
            "z": ["ز", "ذ", "ظ"],
        },
    }

    ar_bigrams = {
        "السلام": ["عليكم"],
        "عليكم": ["ورحمة"],
        "صباح": ["الخير", "النور"],
        "مساء": ["الخير", "النور"],
        "كيف": ["حالك", "العمل", "اليوم"],
        "الحمد": ["لله"],
        "إن": ["شاء"],
        "شاء": ["الله"],
        "من": ["فضلك"],
        "تصبح": ["على"],
        "على": ["خير"],
        "شكرا": ["جزيلا", "لك"],
        "أهلا": ["بك", "وسهلا"],
        "لوحة": ["مفاتيح"],
        "مفاتيح": ["ذكية"],
        "يوم": ["سعيد", "جميل"],
        "أديس": ["أبابا"],
        "اللغة": ["العربية"],
        "بخير": ["الحمد"],
        "مرحبا": ["بك", "صديقي"],
    }

    layouts = {
        "am_fidel_grid": {
            "id": "am_fidel_grid",
            "language": "am",
            "mode": "direct",
            "direction": "ltr",
            "rows": [
                ["ሀ", "ለ", "ሐ", "መ", "ሠ", "ረ", "ሰ", "ሸ", "ቀ", "በ"],
                ["ቨ", "ተ", "ቸ", "ኀ", "ነ", "ኘ", "አ", "ከ", "ኸ", "ወ"],
                ["ዐ", "ዘ", "ዠ", "የ", "ደ", "ጀ", "ገ", "ጠ", "ጨ", "ጰ"],
                ["ጸ", "ፀ", "ፈ", "ፐ", "።", "፣", "፤", "፧"],
            ],
            "labiovelar_rows": [
                ["ቈ", "ቊ", "ቋ", "ቌ", "ቍ", "ኈ", "ኊ", "ኋ", "ኌ", "ኍ"],
                ["ኰ", "ኲ", "ኳ", "ኴ", "ኵ", "ጐ", "ጒ", "ጓ", "ጔ", "ጕ"],
                ["ዀ", "ዂ", "ዃ", "ዄ", "ዅ", "ፘ", "ፙ", "ፚ", "፠", "፨"],
            ],
            "special_ethiopic_row": ["ቐ", "ቑ", "ቒ", "ቓ", "ቔ", "ቕ", "ቖ", "፡", "፥", "፦"],
            "vowel_order_labels": ["e", "u", "i", "a", "ie", "∅", "o", "wa"],
            "vowel_bar_hint": "Tap any base Fidel to expand all 7 vowel orders (+ labialized form where assigned).",
        },
        "am_phonetic": {
            "id": "am_phonetic",
            "language": "am",
            "mode": "phonetic",
            "direction": "ltr",
            "rows": [
                ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
                ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
                ["a", "s", "d", "f", "g", "h", "j", "k", "l"],
                ["SHIFT", "z", "x", "c", "v", "b", "n", "m", "BACKSPACE"],
            ],
            "punctuation_row": ["።", "፣", "፤", "፥", "፦", "፧", "፡", "፨"],
        },
        "en_qwerty": {
            "id": "en_qwerty",
            "language": "en",
            "mode": "direct",
            "direction": "ltr",
            "rows": [
                ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
                ["q", "w", "e", "r", "t", "y", "u", "i", "o", "p"],
                ["a", "s", "d", "f", "g", "h", "j", "k", "l"],
                ["SHIFT", "z", "x", "c", "v", "b", "n", "m", "BACKSPACE"],
            ],
            "punctuation_row": [".", ",", "!", "?", "'", "\"", "-", ":"],
        },
        "ar_101": {
            "id": "ar_101",
            "language": "ar",
            "mode": "direct",
            "direction": "rtl",
            "rows": [
                ["ذ", "ض", "ص", "ث", "ق", "ف", "غ", "ع", "ه", "خ", "ح", "ج", "د"],
                ["ش", "س", "ي", "ب", "ل", "ا", "ت", "ن", "م", "ك", "ط"],
                ["SHIFT", "ئ", "ء", "ؤ", "ر", "لا", "ى", "ة", "و", "ز", "ظ", "BACKSPACE"],
            ],
            "tashkeel_row": ["\u064E", "\u064F", "\u0650", "\u0651", "\u0652", "\u064B", "\u064C", "\u064D"],
            "punctuation_row": [".", "،", "؛", "؟", "!", "-", "ـ", "«", "»"],
        },
        "numbers_symbols": {
            "id": "numbers_symbols",
            "language": "mul",
            "mode": "direct",
            "direction": "ltr",
            "rows": [
                ["1", "2", "3", "4", "5", "6", "7", "8", "9", "0"],
                ["@", "#", "$", "%", "&", "-", "+", "(", ")", "/"],
                ["*", "\"", "'", ":", ";", "!", "?", "።", "،", "BACKSPACE"],
            ],
            "ethiopic_numerals_row": ["፩", "፪", "፫", "፬", "፭", "፮", "፯", "፰", "፱", "፲", "፳", "፻", "፼"],
            "arabic_indic_row": ["٠", "١", "٢", "٣", "٤", "٥", "٦", "٧", "٨", "٩"],
        },
        "symbols_ext": {
            "id": "symbols_ext",
            "language": "mul",
            "mode": "direct",
            "direction": "ltr",
            "rows": [
                ["~", "`", "|", "•", "√", "π", "÷", "×", "¶", "△"],
                ["£", "€", "¥", "¢", "^", "°", "=", "{", "}", "\\"],
                ["%", "©", "®", "™", "✓", "[", "]", "<", ">", "BACKSPACE"],
            ],
            "ethiopic_numerals_row": ["፴", "፵", "፶", "፷", "፸", "፹", "፺", "፻", "፼"],
            "arabic_indic_row": ["«", "»", "؛", "؟", "،", "ـ", "‰", "№"],
        },
    }

    long_press = {
        "en": {
            "1": ["¹", "½", "⅓", "፩", "١"],
            "2": ["²", "⅔", "፪", "٢"],
            "3": ["³", "¾", "፫", "٣"],
            "4": ["⁴", "፬", "٤"],
            "5": ["⁵", "፭", "٥"],
            "6": ["⁶", "፮", "٦"],
            "7": ["⁷", "፯", "٧"],
            "8": ["⁸", "፰", "٨"],
            "9": ["⁹", "፱", "٩"],
            "0": ["⁰", "°", "፲", "٠"],
            "a": ["à", "á", "â", "ä", "æ", "ã", "å", "@"],
            "c": ["ç", "ć", "č"],
            "e": ["è", "é", "ê", "ë", "ē"],
            "i": ["ì", "í", "î", "ï", "ī"],
            "n": ["ñ", "ń"],
            "o": ["ò", "ó", "ô", "ö", "õ", "ø", "ō"],
            "s": ["ß", "ś", "š", "$"],
            "u": ["ù", "ú", "û", "ü", "ū"],
            "y": ["ý", "ÿ"],
            "z": ["ž", "ź", "ż"],
            ".": [",", "!", "?", ":", ";", "…", "-", "'"],
        },
        "ar": {
            "ا": ["أ", "إ", "آ", "ٱ", "ى"],
            "ه": ["ة", "ـ"],
            "ي": ["ى", "ئ", "ی"],
            "و": ["ؤ", "ۆ"],
            "ك": ["گ", "ک"],
            "ب": ["پ"],
            "ج": ["چ"],
            "ف": ["ڤ"],
            "ح": ["خ", "ج"],
            "ط": ["ظ"],
            "ص": ["ض"],
            "س": ["ش"],
            "د": ["ذ"],
            "ر": ["ز"],
            "ع": ["غ"],
            "ق": ["ڨ"],
            ".": ["،", "؛", "؟", "!", "«", "»", "…"],
        },
        "am": {
            "ሀ": ["ሐ", "ኀ", "ኈ"],
            "ሰ": ["ሠ"],
            "አ": ["ዐ", "ዓ", "ኣ"],
            "ጸ": ["ፀ"],
            "ቀ": ["ቈ", "ቊ", "ቋ", "ቌ", "ቍ", "ቐ"],
            "ከ": ["ኰ", "ኲ", "ኳ", "ኴ", "ኵ", "ኸ"],
            "ገ": ["ጐ", "ጒ", "ጓ", "ጔ", "ጕ"],
            "ኸ": ["ዀ", "ዂ", "ዃ", "ዄ", "ዅ"],
            "።": ["፣", "፤", "፥", "፦", "፧", "፡", "፨", "፠"],
        },
    }

    # Merge v1.2.0 verified lexicon expansions (deduplicated)
    seen_am = {e["word"] for e in am_dictionary}
    for word, freq, roman, gloss in AM_EXTRA_ENTRIES:
        if word not in seen_am:
            seen_am.add(word)
            am_dictionary.append({"word": word, "freq": freq, "roman": roman, "gloss": gloss})
    for k, vals in AM_EXTRA_BIGRAMS.items():
        cur = am_bigrams.setdefault(k, [])
        for v in vals:
            if v not in cur:
                cur.append(v)

    base_en_count = len(en_dictionary)
    for w in EN_EXTRA_WORDS:
        if w.lower() not in seen_en:
            seen_en.add(w.lower())
            en_dictionary.append({"word": w, "freq": max(80, 195 - (len(en_dictionary) - base_en_count) // 10)})
    for k, vals in EN_EXTRA_BIGRAMS.items():
        cur = en_bigrams.setdefault(k, [])
        for v in vals:
            if v not in cur:
                cur.append(v)

    seen_ar = {e["word"] for e in ar_dictionary}
    for word, voweled, freq, arabizi, gloss in AR_EXTRA_ENTRIES:
        if word not in seen_ar:
            seen_ar.add(word)
            ar_dictionary.append({
                "word": word,
                "voweled": voweled,
                "freq": freq,
                "arabizi": arabizi,
                "gloss": gloss,
            })
    for k, vals in AR_EXTRA_BIGRAMS.items():
        cur = ar_bigrams.setdefault(k, [])
        for v in vals:
            if v not in cur:
                cur.append(v)

    def write_json(path: Path, obj):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(obj, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    write_json(PACKS_DIR / "schema" / "language_pack.schema.json", schema)

    write_json(PACKS_DIR / "am" / "manifest.json", am_manifest)
    write_json(PACKS_DIR / "am" / "fidel_table.json", fidel_table)
    write_json(PACKS_DIR / "am" / "dictionary.json", am_dictionary)
    write_json(PACKS_DIR / "am" / "abbreviations.json", am_abbreviations)
    write_json(PACKS_DIR / "am" / "bigrams.json", am_bigrams)

    write_json(PACKS_DIR / "en" / "manifest.json", en_manifest)
    write_json(PACKS_DIR / "en" / "dictionary.json", en_dictionary)
    write_json(PACKS_DIR / "en" / "bigrams.json", en_bigrams)

    write_json(PACKS_DIR / "ar" / "manifest.json", ar_manifest)
    write_json(PACKS_DIR / "ar" / "dictionary.json", ar_dictionary)
    write_json(PACKS_DIR / "ar" / "arabizi_map.json", arabizi_map)
    write_json(PACKS_DIR / "ar" / "bigrams.json", ar_bigrams)

    for name, layout in layouts.items():
        write_json(LAYOUTS_DIR / f"{name}.json", layout)
    write_json(LAYOUTS_DIR / "long_press.json", long_press)

    return {
        "version": VERSION,
        "fidel_table": fidel_table,
        "am": {"manifest": am_manifest, "dictionary": am_dictionary, "abbreviations": am_abbreviations, "bigrams": am_bigrams},
        "en": {"manifest": en_manifest, "dictionary": en_dictionary, "bigrams": en_bigrams},
        "ar": {"manifest": ar_manifest, "dictionary": ar_dictionary, "arabizi_map": arabizi_map, "bigrams": ar_bigrams},
        "layouts": layouts,
        "long_press": long_press,
    }


def _cpp_str(s: str) -> str:
    # Escape as UTF-8 literal safely for C++17 (GCC/Clang/MSVC compatible)
    esc = s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\r", "\\r")
    return f'"{esc}"'


def generate_cpp_fidel_header(fidel_table: dict) -> None:
    lines = [
        "// Auto-generated by tools/generate_assets.py — DO NOT EDIT MANUALLY.",
        "#pragma once",
        "#include <array>",
        "#include <cstdint>",
        "#include <string_view>",
        "",
        "namespace lisankey::generated {",
        "",
        "struct FidelFamily {",
        "    char32_t base_cp;",
        "    std::string_view latin_key;",
        "    uint8_t priority;",
        "};",
        "",
        "struct FidelEntry {",
        "    std::string_view latin;",
        "    char32_t codepoint;",
        "    uint8_t priority;",
        "    std::string_view family;",
        "};",
        "",
        f"inline constexpr std::array<FidelFamily, {len(fidel_table['families'])}> kFidelFamilies = {{{{",
    ]
    for fam in fidel_table["families"]:
        cp = int(fam["base_codepoint"][2:], 16)
        lines.append(f'    {{0x{cp:04X}u, {_cpp_str(fam["latin_key"])}, {fam["priority"]}}},')
    lines.append("}};")
    lines.append("")

    entries = []
    for lat, cands in sorted(fidel_table["latin_to_syllables"].items()):
        for cand in cands[:4]:
            cp = ord(cand["char"])
            entries.append((lat, cp, cand["priority"], cand["family"]))

    lines.append(f"inline constexpr std::array<FidelEntry, {len(entries)}> kFidelSyllables = {{{{")
    for lat, cp, pri, fam_key in entries:
        lines.append(f'    {{{_cpp_str(lat)}, 0x{cp:04X}u, {pri}, {_cpp_str(fam_key)}}},')
    lines.append("}};")
    lines.append("")
    lines.append("} // namespace lisankey::generated")
    lines.append("")

    CPP_FIDEL_HEADER.parent.mkdir(parents=True, exist_ok=True)
    CPP_FIDEL_HEADER.write_text("\n".join(lines), encoding="utf-8")


def generate_cpp_engine_data_header(bundle: dict) -> None:
    am_dict = bundle["am"]["dictionary"]
    en_dict = bundle["en"]["dictionary"]
    ar_dict = bundle["ar"]["dictionary"]
    am_abbr = bundle["am"]["abbreviations"]
    am_bigrams = bundle["am"]["bigrams"]
    en_bigrams = bundle["en"]["bigrams"]
    ar_bigrams = bundle["ar"]["bigrams"]
    arabizi_map = bundle["ar"]["arabizi_map"]

    lines = [
        "// Auto-generated by tools/generate_assets.py — DO NOT EDIT MANUALLY.",
        f"// LisanKey engine data v{VERSION}",
        "#pragma once",
        "#include <array>",
        "#include <cstdint>",
        "#include <string_view>",
        "",
        "namespace lisankey::data {",
        "",
        "struct AmDictEntry {",
        "    std::string_view word;",
        "    int freq;",
        "    std::string_view gloss;",
        "};",
        "",
        "struct RomanPair {",
        "    std::string_view roman;",
        "    std::string_view word;",
        "    int freq;",
        "    std::string_view gloss;",
        "};",
        "",
        "struct EnDictEntry {",
        "    std::string_view word;",
        "    int freq;",
        "};",
        "",
        "struct ArDictEntry {",
        "    std::string_view word;",
        "    std::string_view voweled;",
        "    int freq;",
        "    std::string_view gloss;",
        "};",
        "",
        "struct AbbrEntry {",
        "    std::string_view abbr;",
        "    std::string_view expansion;",
        "    std::string_view gloss;",
        "};",
        "",
        "struct BigramPair {",
        "    std::string_view prev;",
        "    std::string_view next;",
        "};",
        "",
        "struct MapPair {",
        "    std::string_view key;",
        "    std::string_view value;",
        "    uint8_t rank;",
        "};",
        "",
        f"inline constexpr std::array<AmDictEntry, {len(am_dict)}> kAmDict = {{{{",
    ]
    for e in am_dict:
        lines.append(f'    {{{_cpp_str(e["word"])}, {int(e["freq"])}, {_cpp_str(e.get("gloss", ""))}}},')
    lines.append("}};")
    lines.append("")

    am_roman_pairs = []
    for e in am_dict:
        for r in e.get("roman", []):
            am_roman_pairs.append((r.lower(), e["word"], int(e["freq"]), e.get("gloss", "")))
    am_roman_pairs.sort(key=lambda x: (x[0], -x[2]))
    lines.append(f"inline constexpr std::array<RomanPair, {len(am_roman_pairs)}> kAmRoman = {{{{")
    for r, w, f, g in am_roman_pairs:
        lines.append(f'    {{{_cpp_str(r)}, {_cpp_str(w)}, {f}, {_cpp_str(g)}}},')
    lines.append("}};")
    lines.append("")

    lines.append(f"inline constexpr std::array<AbbrEntry, {len(am_abbr)}> kAmAbbreviations = {{{{")
    for a in am_abbr:
        lines.append(f'    {{{_cpp_str(a["abbr"])}, {_cpp_str(a["expansion"])}, {_cpp_str(a.get("gloss", ""))}}},')
    lines.append("}};")
    lines.append("")

    am_bg_pairs = [(k, v) for k, vs in am_bigrams.items() for v in vs]
    lines.append(f"inline constexpr std::array<BigramPair, {len(am_bg_pairs)}> kAmBigrams = {{{{")
    for k, v in am_bg_pairs:
        lines.append(f'    {{{_cpp_str(k)}, {_cpp_str(v)}}},')
    lines.append("}};")
    lines.append("")

    lines.append(f"inline constexpr std::array<EnDictEntry, {len(en_dict)}> kEnDict = {{{{")
    for e in en_dict:
        lines.append(f'    {{{_cpp_str(e["word"])}, {int(e["freq"])}}},')
    lines.append("}};")
    lines.append("")

    en_bg_pairs = [(k, v) for k, vs in en_bigrams.items() for v in vs]
    lines.append(f"inline constexpr std::array<BigramPair, {len(en_bg_pairs)}> kEnBigrams = {{{{")
    for k, v in en_bg_pairs:
        lines.append(f'    {{{_cpp_str(k)}, {_cpp_str(v)}}},')
    lines.append("}};")
    lines.append("")

    lines.append(f"inline constexpr std::array<ArDictEntry, {len(ar_dict)}> kArDict = {{{{")
    for e in ar_dict:
        lines.append(f'    {{{_cpp_str(e["word"])}, {_cpp_str(e.get("voweled", e["word"]))}, {int(e["freq"])}, {_cpp_str(e.get("gloss", ""))}}},')
    lines.append("}};")
    lines.append("")

    ar_roman_pairs = []
    for e in ar_dict:
        for r in e.get("arabizi", []):
            ar_roman_pairs.append((r.lower(), e["word"], int(e["freq"]), e.get("gloss", "")))
    ar_roman_pairs.sort(key=lambda x: (x[0], -x[2]))
    lines.append(f"inline constexpr std::array<RomanPair, {len(ar_roman_pairs)}> kArArabizi = {{{{")
    for r, w, f, g in ar_roman_pairs:
        lines.append(f'    {{{_cpp_str(r)}, {_cpp_str(w)}, {f}, {_cpp_str(g)}}},')
    lines.append("}};")
    lines.append("")

    ar_bg_pairs = [(k, v) for k, vs in ar_bigrams.items() for v in vs]
    lines.append(f"inline constexpr std::array<BigramPair, {len(ar_bg_pairs)}> kArBigrams = {{{{")
    for k, v in ar_bg_pairs:
        lines.append(f'    {{{_cpp_str(k)}, {_cpp_str(v)}}},')
    lines.append("}};")
    lines.append("")

    az_multi = [(k, v, idx) for k, vs in arabizi_map["multi"].items() for idx, v in enumerate(vs)]
    lines.append(f"inline constexpr std::array<MapPair, {len(az_multi)}> kArabiziMulti = {{{{")
    for k, v, idx in az_multi:
        lines.append(f'    {{{_cpp_str(k)}, {_cpp_str(v)}, {idx}}},')
    lines.append("}};")
    lines.append("")

    az_single = [(k, v, idx) for k, vs in arabizi_map["single"].items() for idx, v in enumerate(vs)]
    lines.append(f"inline constexpr std::array<MapPair, {len(az_single)}> kArabiziSingle = {{{{")
    for k, v, idx in az_single:
        lines.append(f'    {{{_cpp_str(k)}, {_cpp_str(v)}, {idx}}},')
    lines.append("}};")
    lines.append("")

    lines.append("} // namespace lisankey::data")
    lines.append("")

    CPP_ENGINE_DATA_HEADER.parent.mkdir(parents=True, exist_ok=True)
    CPP_ENGINE_DATA_HEADER.write_text("\n".join(lines), encoding="utf-8")


def generate_web_bundle(bundle: dict) -> None:
    compact = {
        "version": VERSION,
        "am": {
            "families": [
                {
                    "key": f["latin_key"],
                    "base": f["base_char"],
                    "forms": [x["char"] for x in f["forms"]],
                }
                for f in bundle["fidel_table"]["families"]
            ],
            "latin_to_syllables": {
                k: [c["char"] for c in v[:5]]
                for k, v in bundle["fidel_table"]["latin_to_syllables"].items()
            },
            "punctuation": bundle["fidel_table"]["punctuation"],
            "numerals": bundle["fidel_table"]["numerals"],
            "dictionary": bundle["am"]["dictionary"],
            "abbreviations": bundle["am"]["abbreviations"],
            "bigrams": bundle["am"]["bigrams"],
        },
        "en": {
            "dictionary": bundle["en"]["dictionary"],
            "bigrams": bundle["en"]["bigrams"],
        },
        "ar": {
            "dictionary": bundle["ar"]["dictionary"],
            "arabizi_map": bundle["ar"]["arabizi_map"],
            "bigrams": bundle["ar"]["bigrams"],
        },
        "layouts": bundle["layouts"],
        "long_press": bundle["long_press"],
    }
    js = (
        "// Auto-generated by tools/generate_assets.py — DO NOT EDIT MANUALLY.\n"
        f"// LisanKey v{VERSION} offline zero-fetch bundle (works via file://).\n"
        "window.LISANKEY_DATA = "
        + json.dumps(compact, ensure_ascii=False, separators=(",", ":"))
        + ";\n"
    )
    WEB_BUNDLE.parent.mkdir(parents=True, exist_ok=True)
    WEB_BUNDLE.write_text(js, encoding="utf-8")


def main() -> None:
    fidel_table = build_fidel_table()
    bundle = build_language_packs(fidel_table)
    generate_cpp_fidel_header(fidel_table)
    generate_cpp_engine_data_header(bundle)
    generate_web_bundle(bundle)
    print(
        f"Generated LisanKey v{VERSION} assets: "
        f"{len(fidel_table['families'])} Fidel families, "
        f"{len(fidel_table['latin_to_syllables'])} phonetic sequences, "
        f"{len(bundle['am']['dictionary'])} AM words, "
        f"{len(bundle['en']['dictionary'])} EN words, "
        f"{len(bundle['ar']['dictionary'])} AR words."
    )


if __name__ == "__main__":
    main()
