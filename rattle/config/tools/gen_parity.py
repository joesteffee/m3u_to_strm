#!/usr/bin/env python3
"""Regenerate the generated parity section of rattle/config/src/lib.rt.

The section between the markers holds one replay of every
`should_filter_channel` case from tests/fixtures/parity.json (recorded from
parse_m3u.py, the behavioural oracle). Each case goes through the same
env-parsing path the binary uses — the two code lists are joined with ","
into INCLUDE_COUNTRY_CODES / FILTER_COUNTRY_CODES, parsed by build_in,
resolved to a CountryRule, and filtered — exactly like the oracle's
tests/parity.rs. should_filter_channel is the only fixture group this crate
replays (the naming functions belong to //naming, the path mappings to
//paths).

Usage:  python3 rattle/config/tools/gen_parity.py
Idempotent: safe to re-run after editing parity.json.
"""

import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", "..", ".."))
PARITY = os.path.join(ROOT, "tests", "fixtures", "parity.json")
LIB = os.path.join(ROOT, "rattle", "config", "src", "lib.rt")

CASE_BEGIN = "// ---- BEGIN GENERATED PARITY CASES (tools/gen_parity.py) ----"
CASE_END = "// ---- END GENERATED PARITY CASES ----"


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


def cases_section(cases):
    lines = []
    lines.append("/// Every `should_filter_channel` case from tests/fixtures/parity.json,")
    lines.append("/// replayed through the env-parsing path (sfc_case). Generated — do not edit.")
    lines.append("#[test]")
    lines.append("fn parity_should_filter_channel() {")
    emitted = 0
    for i, c in enumerate(cases):
        args = c["args"]
        if len(args) != 3:
            print("WARNING: case %d has %d args, skipped" % (i, len(args)), file=sys.stderr)
            continue
        name, allow, block = args
        ok = isinstance(name, str)
        for v in (allow, block):
            if not isinstance(v, list) or any(not isinstance(x, str) for x in v):
                ok = False
        if not ok:
            print("WARNING: case %d has malformed args, skipped" % i, file=sys.stderr)
            continue
        expect = c["expect"]
        if not isinstance(expect, bool):
            print("WARNING: case %d expect is not a bool, skipped" % i, file=sys.stderr)
            continue
        want = "true" if expect else "false"
        lines.append(
            "    if sfc_case(%s, %s, %s) != %s { panic!(\"parity case %d\"); }"
            % (rquote(name), rquote(",".join(allow)), rquote(",".join(block)), want, i)
        )
        emitted += 1
    lines.append("}")
    lines.append("")
    print("parity_should_filter_channel: %d cases emitted" % emitted)
    return "\n".join(lines)


def insert_section(text, begin, end, body):
    bi = text.index(begin)
    ei = text.index(end)
    head = bi + len(begin)
    return text[:head] + "\n" + body + text[ei:]


def main():
    with open(PARITY, encoding="utf-8") as f:
        data = json.load(f)
    cases = [c for c in data["cases"] if c["fn"] == "should_filter_channel"]
    print("should_filter_channel cases: %d" % len(cases))
    if len(cases) != 184:
        print("WARNING: expected 184 cases, found %d" % len(cases), file=sys.stderr)
    with open(LIB, encoding="utf-8") as f:
        text = f.read()
    text = insert_section(text, CASE_BEGIN, CASE_END, cases_section(cases))
    with open(LIB, "w", encoding="utf-8") as f:
        f.write(text)
    print("wrote %s" % LIB)


if __name__ == "__main__":
    main()