#!/usr/bin/env python3
"""Regenerate the generated sections of rattle/naming/src/lib.rt.

Two sections are maintained between markers in lib.rt:

1. GENERATED PATTERNS — every `static_re!(NAME, r"...")` / `r#"..."#` declaration
   in src/naming.rs, extracted verbatim and re-emitted as `fn pat_name() -> &str`
   with Rattle string-literal escaping applied. The Rust oracle is the single
   source of truth: patterns are never retyped by hand.

2. GENERATED PARITY CASES — the six naming functions from tests/fixtures/parity.json
   (recorded from parse_m3u.py, the behavioural oracle), one assert per case.
   should_filter_channel / convert_to_emby_path in the fixture file belong to
   other oracle modules (later crates) and are skipped here.

Usage:  python3 rattle/naming/tools/gen_parity.py
Idempotent: safe to re-run after editing src/naming.rs or parity.json.
"""

import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
NAMING_RS = os.path.join(ROOT, "src", "naming.rs")
PARITY = os.path.join(ROOT, "tests", "fixtures", "parity.json")
LIB = os.path.join(ROOT, "rattle", "naming", "src", "lib.rt")

PAT_BEGIN = "// ---- BEGIN GENERATED PATTERNS (tools/gen_parity.py) ----"
PAT_END = "// ---- END GENERATED PATTERNS ----"
CASE_BEGIN = "// ---- BEGIN GENERATED PARITY CASES (tools/gen_parity.py) ----"
CASE_END = "// ---- END GENERATED PARITY CASES ----"

# fixture fn -> (rattle fn, kind)
#   str: fn(&str) -> String
#   se:  fn(&str) -> (String, String)
#   opt: fn(&str) -> Option<String>   (compare via opt_case)
#   opt_str: fn(&str) -> Option<&str> (compare via opt_case_str)
FN_KIND = {
    "safe_filename": ("safe_filename", "str"),
    "parse_movie_name": ("parse_movie_name", "str"),
    "parse_series_name": ("parse_series_name", "str"),
    "extract_season_episode": ("extract_season_episode", "se"),
    "extract_content_id": ("extract_content_id", "opt"),
    "extract_country_code": ("extract_country_code", "opt_str"),
}
FN_ORDER = [
    "safe_filename",
    "parse_movie_name",
    "parse_series_name",
    "extract_season_episode",
    "extract_content_id",
    "extract_country_code",
]


def rattlescape(s):
    out = []
    for ch in s:
        o = ord(ch)
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\t":
            out.append("\\t")
        elif ch == "\r":
            out.append("\\r")
        elif o < 32 or o == 127:
            out.append("\\u{%x}" % o)
        else:
            out.append(ch)
    return "".join(out)


def rquote(s):
    return '"' + rattlescape(s) + '"'


def extract_patterns():
    order = []
    pats = {}
    # Both declaration shapes: single-line `static_re!(NAME, r"...");` and
    # multi-line `static_re!(\n    NAME,\n    r"..."\n);`. Hash form r#"..."#
    # first (its content may contain plain quotes); raw strings never contain
    # an unescaped `"`, so the non-greedy close is exact.
    pat_re = re.compile(
        r'static_re!\(\s*(\w+)\s*,\s*(?:r#"(.*?)"#|r"(.*?)")\s*\)\s*;', re.S
    )
    with open(NAMING_RS, encoding="utf-8") as f:
        content = f.read()
    for m in pat_re.finditer(content):
        name = m.group(1)
        pat = m.group(2) if m.group(2) is not None else m.group(3)
        if name in pats:
            print("WARNING: duplicate pattern %s" % name, file=sys.stderr)
        pats[name] = pat
        order.append(name)
    return order, pats


def patterns_section(order, pats):
    lines = []
    for name in order:
        fn = "pat_" + name.lower()
        lines.append('fn %s() -> &\'static str { "%s" }' % (fn, rattlescape(pats[name])))
        lines.append("")
    return "\n".join(lines)


def cases_section(cases):
    by_fn = {}
    skipped = {}
    for c in cases:
        fn = c["fn"]
        if fn in FN_KIND:
            by_fn.setdefault(fn, []).append(c)
        else:
            skipped[fn] = skipped.get(fn, 0) + 1
    lines = []
    for fn in FN_ORDER:
        rfn, kind = FN_KIND[fn]
        group = by_fn.get(fn, [])
        lines.append("#[test]")
        lines.append("fn parity_%s() {" % fn)
        for i, c in enumerate(group):
            args = c["args"]
            if len(args) != 1:
                print("WARNING: %s case with %d args skipped" % (fn, len(args)), file=sys.stderr)
                continue
            arg = args[0]
            if arg is None:
                arg = ""
            arg = rquote(arg)
            expect = c["expect"]
            if kind == "str":
                lines.append(
                    '    assert_eq!(%s(%s).as_str(), %s);' % (rfn, arg, rquote(expect))
                )
            elif kind == "se":
                if not (isinstance(expect, list) and len(expect) == 2):
                    print("WARNING: %s case with bad expect skipped" % fn, file=sys.stderr)
                    continue
                lines.append("    let (s%d, e%d) = %s(%s);" % (i, i, rfn, arg))
                lines.append('    assert_eq!(s%d.as_str(), %s);' % (i, rquote(expect[0])))
                lines.append('    assert_eq!(e%d.as_str(), %s);' % (i, rquote(expect[1])))
            elif kind == "opt":
                exp = '""' if expect is None else rquote(expect)
                lines.append('    assert_eq!(opt_case(%s(%s)), %s);' % (rfn, arg, exp))
            elif kind == "opt_str":
                exp = '""' if expect is None else rquote(expect)
                lines.append('    assert_eq!(opt_case_str(%s(%s)), %s);' % (rfn, arg, exp))
        lines.append("}")
        lines.append("")
        print("parity_%s: %d cases" % (fn, len(group)))
    if skipped:
        print("skipped (other modules): %s" % skipped)
    return "\n".join(lines)


def insert_section(text, begin, end, body):
    bi = text.index(begin)
    ei = text.index(end)
    head = bi + len(begin)
    return text[:head] + "\n" + body + text[ei:]


def main():
    order, pats = extract_patterns()
    if len(order) != 18:
        print("WARNING: expected 18 patterns, found %d" % len(order), file=sys.stderr)
    print("patterns extracted: %d" % len(order))
    with open(PARITY, encoding="utf-8") as f:
        data = json.load(f)
    cases = data["cases"]
    print("fixture cases total: %d" % len(cases))
    with open(LIB, encoding="utf-8") as f:
        text = f.read()
    text = insert_section(text, PAT_BEGIN, PAT_END, patterns_section(order, pats))
    text = insert_section(text, CASE_BEGIN, CASE_END, cases_section(cases))
    with open(LIB, "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote %s" % LIB)


if __name__ == "__main__":
    main()