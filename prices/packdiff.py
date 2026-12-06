#!/usr/bin/env python3
"""Move a browser collector's packed text with less copying, by sending only what changed since last week.

    python3 prices/packdiff.py hashes <src>                      # short hashes of the lines in <src>'s last pack
    python3 prices/packdiff.py expand <src> <compact file> --sha1 <12 hex>
                                                                 # rebuild prices/data/raw/<src>-<today>.pack

In the browser, `await __mmgPackDiff('<hashes>')` returns the full pack's SHA-1 and turns every line that was in
last week's pack into "=<hash>|<price>" (the price travels separately because Mercari's US$ prices move with the
exchange rate); read the result with __mmgDiffChunk(0), __mmgDiffChunk(1), ... into a compact file. `expand` puts
the full lines back from the earlier packs in prices/data/raw/ and refuses to write unless the SHA-1 matches.
Standard library only.
"""
import argparse
import hashlib
import sys
from datetime import date
from pathlib import Path

RAW = Path(__file__).resolve().parent / "data" / "raw"


def norm(line):
    """The line without its price, and the price (None for lines that have none)."""
    head, tab, tail = line.partition("\t")
    if line.startswith("R "):
        f = head.split(",")
        if len(f) > 3:
            p, f[3] = f[3], ""
            return ",".join(f) + tab + tail, p
    if line.startswith("#u "):
        f = line.split(" ")
        if len(f) > 2:
            p, f[2] = f[2], ""
            return " ".join(f), p
    return line, None


def h8(s):
    return hashlib.sha1(s.encode("utf-8")).hexdigest()[:8]


def set_price(line, p):
    if line.startswith("R "):
        head, tab, tail = line.partition("\t")
        f = head.split(",")
        f[3] = p
        return ",".join(f) + tab + tail
    f = line.split(" ")
    f[2] = p
    return " ".join(f)


def earlier_packs(src, before, n=2):
    packs = sorted(p for p in RAW.glob(f"{src}-????-??-??.pack") if p.stem[len(src) + 1:] < before)
    return packs[-n:]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("hashes")
    a1.add_argument("src")
    a1.add_argument("--date", default=date.today().isoformat(), help="use packs from before this date")
    a2 = sub.add_parser("expand")
    a2.add_argument("src")
    a2.add_argument("compact")
    a2.add_argument("--sha1", required=True, help="the sha1 __mmgPackDiff reported (first 12 hex characters)")
    a2.add_argument("--date", default=date.today().isoformat())
    a = ap.parse_args()
    packs = earlier_packs(a.src, a.date, 1 if a.cmd == "hashes" else 2)
    if a.cmd == "hashes":
        if not packs:
            print("", end="")
            return 0
        lines = packs[-1].read_text(encoding="utf-8").split("\n")
        print(" ".join(sorted({h8(norm(l)[0]) for l in lines})))
        return 0
    known = {}
    for p in packs:
        for l in p.read_text(encoding="utf-8").split("\n"):
            known.setdefault(h8(norm(l)[0]), l)
    out = []
    for l in Path(a.compact).read_text(encoding="utf-8").split("\n"):
        if l.startswith("=") and len(l) >= 10 and l[9] == "|":
            base = known[l[1:9]]
            p = l[10:]
            out.append(set_price(base, p) if norm(base)[1] is not None else base)
        else:
            out.append(l)
    text = "\n".join(out)
    got = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    if got != a.sha1:
        print(f"SHA-1 mismatch: rebuilt text is {got}, browser said {a.sha1}; nothing written", file=sys.stderr)
        return 1
    dest = RAW / f"{a.src}-{a.date}.pack"
    dest.write_text(text, encoding="utf-8", newline="")
    print(f"wrote {dest.relative_to(RAW.parent.parent.parent)} ({len(text)} characters, sha1 {got})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
