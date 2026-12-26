"""Verify the committed examples using only the Python standard library."""

import argparse
import csv
import io
import itertools
import json
from pathlib import Path

TARGET = Path(__file__).with_name("truth.json")


def read(wire):
    # utf-8-sig removes one leading BOM. newline="" keeps CR and LF untouched.
    with io.TextIOWrapper(
        io.BytesIO(wire.encode("utf-8")), encoding="utf-8-sig", newline=""
    ) as source:
        return list(csv.reader(source, strict=True))


def examples():
    originals = {
        "compass": '7,"🧭,""\r\n",\r\n',
        "twoRows": 'a,b\r\nc,"d"',
        "noTerminator": '042,"north, west","say ""hello""",',
        "newlines": '"line 1\r\nline 2","lone\rlone\n",ok\r\n',
        "blankRecords": '\r\n""\r\n,\r\n,,\r\n\r\n',
        "quotes": '"","""","A""B","""x"""\r\n',
        "unicode": '\ufeff地点,café,𝄞\r\n北,☂,中\ufeff心\r\n',
        "spaces": ' first , second ,   \r\n"  final  "',
        "empty": '',
    }
    output = {name: {"wire": wire, "rows": read(wire)} for name, wire in originals.items()}

    # Generate a wider valid sample independently of the JS implementation.
    tokens = ["", "A", "é", "鳥", "🧭", "q,r", 's"t', "u\r\nv", "w\nx", "y\rz"]
    pairs = [list(pair) for pair in itertools.product(tokens, repeat=2)]
    target = io.StringIO(newline="")
    csv.writer(target, lineterminator="\r\n").writerows(pairs)
    wire = target.getvalue()
    parsed = read(wire)
    if parsed != pairs:
        raise ValueError("Unexpected Python writer/reader round trip")
    output["pairs"] = {"wire": wire, "rows": parsed}
    return output


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--write", action="store_true", help="regenerate truth.json")
    expected = examples()
    if cli.parse_args().write:
        # One line per named sample. Escape the invisible BOM for review.
        items = (json.dumps(k) + ": " + json.dumps(v, ensure_ascii=False)
                 for k, v in expected.items())
        text = "{\n  " + ",\n  ".join(items) + "\n}\n"
        TARGET.write_bytes(text.replace("\ufeff", "\\ufeff").encode("utf-8"))
    if json.loads(TARGET.read_text(encoding="utf-8")) != expected:
        raise SystemExit("truth.json differs from Python csv.reader")
    count = sum(len(v["rows"]) for v in expected.values())
    print(f"Python csv.reader agrees on {len(expected)} inputs and {count} records.")
