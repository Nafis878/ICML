"""Copy six stages' console output out of a rerun's run logs (protocol/phase0_reproduction.md, Amendment 6).

Six numbers in the paper are read from a stage's console output, saved as a text file when the logged
results were made. The rerun of 2026-12-22/23 ran before run_all.ps1 saved these files, but its run
logs hold the console output of every stage. Each file is copied verbatim from the line ranges fixed
in Amendment 6; every range is checked against its first line, its last line and the line after it,
so a shifted log fails instead of being copied. Existing files are never overwritten.

Usage:  python -I audit/extract_stage_logs.py --rerun results_rerun [--record audit/rerun_stage_logs.csv]
"""
import argparse
import csv
import hashlib
import os
import re
import sys

# target, then one or more parts: (run log, first line, last line, first-line rx, last-line rx, next-line rx)
PLAN = [
    ("log_grid_rebuild.txt", [
        ("run_log.txt", 428, 449, r"electricity generation share: [\d,]+ complete windows",
         r"protocol scorers: pairs", r"\s+domain\s+floor\s+growth")]),
    ("log_uci_readmission.txt", [
        ("run_log.txt", 531, 582, r"n [\d,]+, patients [\d,]+", r"Index: \[\]$", r"=== binary ===")]),
    ("log_nextstrain.txt", [
        ("run_log.txt", 721, 745, r"examples \d+ positives \d+", r"\{'split': '2024\+'", r"files \d+")]),
    ("log_classification.txt", [
        ("run_log.txt", 1213, 1723, r"== readmission: n ", r"done$", r"\s+0\s+1\s+2")]),
    ("cls_deep/log.txt", [
        ("run_log.txt", 1927, 1977, r"== readmission: n ", r"\{'dataset': 'readmission', 'seed': 1,",
         r"  readmission s2 logistic_regression#0 "),
        ("run_log_resume2.txt", 1, 622, r"resume: 2 \(dataset, seed\) runs already done", r"done$",
         r"\s+0\s+1\s+2")]),
    ("kg/log.txt", [
        ("run_log_resume2.txt", 765, 860, r"entities \d+ relations \d+", r"H10\s+15\s+15$",
         r"pos\s+synsets\s+pointers")]),
]


def read_lines(path):
    """Lines as PowerShell's Get-Content numbers them (CRLF, LF or CR end a line)."""
    raw = open(path, "rb").read()
    text = raw.decode("utf-8-sig")
    lines = re.split(r"\r\n|\n|\r", text)
    if lines and lines[-1] == "":
        lines.pop()
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rerun", required=True)
    ap.add_argument("--record", default=os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                                     "rerun_stage_logs.csv"))
    a = ap.parse_args()
    logs, rows, out = {}, [], []
    for target, parts in PLAN:
        dest = os.path.join(a.rerun, target)
        if os.path.exists(dest):
            sys.exit(f"refusing to overwrite {dest}")
        body = []
        for src, lo, hi, rx_first, rx_last, rx_next in parts:
            if src not in logs:
                logs[src] = read_lines(os.path.join(a.rerun, src))
            L = logs[src]
            for n, rx, what in ((lo, rx_first, "first"), (hi, rx_last, "last"), (hi + 1, rx_next, "next")):
                if n > len(L) or not re.match(rx, L[n - 1]):
                    sys.exit(f"{target}: {src} line {n} ({what}) does not match {rx!r}")
            body += L[lo - 1:hi]
            rows.append({"file": target, "source": src, "first_line": lo, "last_line": hi})
        data = ("\r\n".join(body) + "\r\n").encode("utf-8")
        out.append((dest, data))
        for r in rows:
            if r["file"] == target:
                r["lines"] = len(body)
                r["bytes"] = len(data)
                r["sha256"] = hashlib.sha256(data).hexdigest()
    for dest, data in out:                     # all checks passed: write
        os.makedirs(os.path.dirname(dest), exist_ok=True)
        with open(dest, "xb") as f:
            f.write(data)
        print(f"wrote {dest} ({len(data)} bytes)")
    with open(a.record, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, ["file", "source", "first_line", "last_line", "lines", "bytes", "sha256"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {a.record}")


if __name__ == "__main__":
    main()
