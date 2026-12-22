#!/usr/bin/env python3
"""Build the anonymised supplementary archive from an allowlist.

What goes in:
- code: every .py under code/ (the analysis scripts, the supportaudit package, the tests), except
  the release tools (this script and scan_release.py);
- protocol/*.json: the protocols fixed before outcomes were analysed;
- results: a logged result file is included only if the full rerun regenerated it
  (status identical or differs in audit/rerun_manifest.csv), so every shipped result has
  generating code in the archive; plus the hand-entered inputs in INPUTS below, each with its
  reason. Result files the current pipeline does not produce are left out and listed;
- audit/numbers_registry.py, audit/number_audit_results.csv, audit/rerun_manifest.csv: the source
  of every number in the paper and the audit output; audit/number_audit_results_rerun.csv (the same
  audit on the full rerun) and audit/extract_stage_logs.py with audit/rerun_stage_logs.csv (how the
  rerun's stage console logs were taken from its run logs);
- paper/paper.tex and paper/theory_appendix.tex (the text the number audit reads);
- docs/feasibility_audit.md, run_all.ps1, requirements.txt and release/README.md (as README.md).

Never included: review/, raw_materials/, colab/, submission/, PLAN.md, CLAUDE.md, .git, backups.

Redaction (archive copies only; the repository files are not changed):
- absolute paths of the build machine in text files become <root>/ or <home>/;
- the label "(revision N)" in the protocol files' "study" field is dropped.

The archive is deterministic (sorted entries, fixed timestamps) and carries MANIFEST.sha256.
Usage: python -I code/make_archive.py [--out submission/supplementary_code.zip]
"""
import argparse
import csv
import glob
import hashlib
import os
import re
import sys
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TOOLS = {"code/make_archive.py", "code/scan_release.py"}
INPUTS = {
    "prophet/prophet_table6_published.csv":
        "published leaderboard (yang2026prophet, Table 6), transcribed; checked against arXiv 2510.17638v2",
}
FIXED = ["run_all.ps1", "requirements.txt", "docs/feasibility_audit.md", "audit/numbers_registry.py",
         "audit/number_audit_results.csv", "audit/rerun_manifest.csv", "audit/number_audit_results_rerun.csv",
         "audit/extract_stage_logs.py", "audit/rerun_stage_logs.csv", "paper/paper.tex",
         "paper/theory_appendix.tex"]
TEXT = (".py", ".ps1", ".txt", ".md", ".csv", ".json", ".tex", ".tsv", ".yaml", ".yml", ".log")
PATH_RX = [
    (re.compile(r"(?i)[a-z]:(?:\\\\|\\|/)users(?:\\\\|\\|/)[^\\/\"'\s]+(?:\\\\|\\|/)downloads(?:\\\\|\\|/)icml"
                r"(?:(?:\\\\|\\|/)revision)?(?:\\\\|\\|/)"), "<root>/"),
    (re.compile(r"(?i)[a-z]:(?:\\\\|\\|/)users(?:\\\\|\\|/)[^\\/\"'\s]+(?:\\\\|\\|/)"), "<home>/"),
    # a user directory cut short (e.g. a command line wrapped in a PowerShell error record)
    (re.compile(r"(?i)[a-z]:(?:\\\\|\\|/)users(?:\\\\|\\|/)[^\\/\"'\s]*"), "<home>"),
]
LABEL_RX = re.compile(r"\s*\(revision \d+\)")


def sha(b):
    return hashlib.sha256(b).hexdigest()


def rel(p):
    return os.path.relpath(p, REPO).replace("\\", "/")


def results_allowlist():
    man = os.path.join(REPO, "audit", "rerun_manifest.csv")
    if not os.path.exists(man):
        sys.exit("make_archive: audit/rerun_manifest.csv is missing (written after the full rerun)")
    keep, left_out = [], []
    with open(man, encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            p = r["path"]
            if r["status"] in ("identical", "differs") and os.path.exists(os.path.join(REPO, "results", p)):
                keep.append(p)
            elif r["status"] == "logged_only":
                (keep if p in INPUTS else left_out).append(p)
    return sorted(set(keep)), sorted(set(left_out) - set(INPUTS))


def redact(name, data):
    if not name.endswith(TEXT):
        return data, 0
    t = data.decode("utf-8", errors="surrogateescape")
    n = 0
    for rx, repl in PATH_RX:
        t, k = rx.subn(repl, t)
        n += k
    if name.startswith("protocol/") and name.endswith(".json"):
        t, k = LABEL_RX.subn("", t)
        n += k
    return t.encode("utf-8", errors="surrogateescape"), n


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(REPO, "submission", "supplementary_code.zip"))
    a = ap.parse_args()

    files = {}   # archive name -> repository path
    for p in sorted(glob.glob(os.path.join(REPO, "code", "**", "*.py"), recursive=True)):
        r = rel(p)
        if r not in TOOLS and "__pycache__" not in r and ".pytest_cache" not in r:
            files[r] = p
    for p in sorted(glob.glob(os.path.join(REPO, "protocol", "*.json"))):
        files[rel(p)] = p
    for r in FIXED:
        p = os.path.join(REPO, r)
        if not os.path.exists(p):
            sys.exit(f"make_archive: missing {r}")
        files[r] = p
    files["README.md"] = os.path.join(REPO, "release", "README.md")
    keep, left_out = results_allowlist()
    for r in keep:
        files["results/" + r] = os.path.join(REPO, "results", r)

    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    lines, n_red = [], {}
    with zipfile.ZipFile(a.out, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name in sorted(files):
            data, k = redact(name, open(files[name], "rb").read())
            if k:
                n_red[name] = k
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, data)
            lines.append(f"{sha(data)}  {name}")
        info = zipfile.ZipInfo("MANIFEST.sha256", date_time=(1980, 1, 1, 0, 0, 0))
        info.external_attr = 0o644 << 16
        z.writestr(info, "\n".join(lines) + "\n")
    print(f"wrote {rel(a.out)}: {len(files)} files ({len(keep)} result files), "
          f"{os.path.getsize(a.out) / 1e6:.1f} MB")
    print(f"redacted in the archive copy: {sum(n_red.values())} occurrence(s) in {len(n_red)} file(s)")
    for name, k in sorted(n_red.items()):
        print(f"  {name}: {k}")
    print(f"logged result files left out (not regenerated by the current pipeline): {len(left_out)}")
    for r in left_out:
        print(f"  results/{r}")


if __name__ == "__main__":
    main()
