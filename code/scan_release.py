#!/usr/bin/env python3
"""Scan a release (the submission PDF and the supplementary archive) for identity leaks and
drafting notes before it leaves the machine.

Identity terms are never written in this file. They are collected when the scan runs:
- every commit author name and email in the git history of this repository;
- the owner name in the URL of every git remote;
- the operating-system account name and home directory;
- alphabetic stems (at least 4 letters) of the names above, so that account variants are caught;
- extra terms from the environment variable SCAN_EXTRA_TERMS (comma separated), if set.
Generic patterns (any email address, user-directory paths, cloud-drive and notebook paths) are
checked as well.

Drafting notes: revision markers ("revision 4", "rev. 3"), "earlier version", TODO/FIXME,
\\PENDING, internal scores, the names of the working-rule files, the coding assistant.

Usage:
    python -I code/scan_release.py --pdf submission/paper.pdf --zip submission/supplementary_code.zip
Exit status 1 if anything is found; each hit is printed with its location.
"""
import argparse
import gzip
import io
import os
import re
import subprocess
import sys
import zipfile

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

GENERIC_IDENTITY = [
    (r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}", "email address"),
    (r"(?i)[a-z]:(?:\\\\|\\|/)+users(?:\\\\|\\|/)+", "Windows user directory"),
    (r"(?<![\w.])/(?:Users|home)/[A-Za-z0-9._-]+", "Unix home directory"),
    (r"(?i)[\\/]downloads[\\/]", "Downloads folder"),
    (r"(?i)drive\.google\.com|/content/drive|colab\.research\.google\.com|MyDrive", "cloud drive / notebook path"),
]
DRAFTING = [
    (r"(?i)\brevision[\s_-]*\d", "revision marker"),
    (r"(?i)\brev\.?[\s_-]*\d", "revision marker"),
    (r"(?i)earlier version", "earlier version"),
    (r"\bTODO\b|\bFIXME\b|\bXXX\b", "TODO"),
    (r"\\PENDING|PENDING\{", "PENDING"),
    (r"(?i)internal score|reviewer score|simulated review|acceptance (?:rate|odds|chance)", "internal assessment"),
    (r"CLAUDE\.md|PLAN\.md|(?i:claude code)", "working-rule file / assistant"),
    (r"(?i)phase[\s_-]?0\b", "process note"),
]


# Known false positives, allowed by default (each is matched against the 50 characters around a hit):
TEMPLATE_ALLOW = [
    r"Anonymous Author <anon\.email@domain\.com>",                          # ICML template placeholder
    r"\\icmlcorrespondingauthor\{Anonymous Authors\}\{anon@example\.com\}",  # anonymous author block
    r"\\newcommand\{\\PENDING\}",       # the macro's definition; uses are caught here and by build.py
    r"inflated reviewer scores",           # the ICLR benchmark's scores (the subject of a study), not a note
]


def git(*args):
    exe = os.environ.get("GIT", "git")
    try:
        r = subprocess.run([exe, "-C", REPO, *args], capture_output=True, text=True, encoding="utf-8", check=False)
        return r.stdout
    except OSError:
        return ""


def identity_terms():
    terms = set()
    for line in git("log", "--all", "--format=%an%x00%ae%x00%cn%x00%ce").splitlines():
        for t in line.split("\x00"):
            t = t.strip()
            if t and t.lower() not in ("github", "noreply@github.com"):
                terms.add(t)
                if "@" in t:
                    terms.add(t.split("@")[0])
    for url in git("remote", "-v").split():
        m = re.search(r"[:/]([A-Za-z0-9_.-]+)/[A-Za-z0-9_.-]+?(?:\.git)?$", url)
        if m and "." not in m.group(1):
            terms.add(m.group(1))
    for k in ("USERNAME", "USER"):
        if os.environ.get(k):
            terms.add(os.environ[k])
    terms.add(os.path.expanduser("~"))
    terms.update(t.strip() for t in os.environ.get("SCAN_EXTRA_TERMS", "").split(",") if t.strip())
    stems = set()
    for t in terms:
        for w in re.findall(r"[A-Za-z]{4,}", t):
            if w.lower() not in ("users", "noreply", "github", "admin", "com"):
                stems.add(w)
    out = {t for t in terms | stems if len(t) >= 4}
    # generic account names are covered by the user-directory patterns; as bare words they are
    # too common in code ("admin", "user") to flag
    return sorted(out - {"ADMIN", "Admin", "admin", "user", "User"}, key=len, reverse=True)


def compile_rules(allow):
    rules = [(re.compile(re.escape(t), re.I), "identity term") for t in identity_terms()]
    rules += [(re.compile(p), why) for p, why in GENERIC_IDENTITY]
    rules += [(re.compile(p), why) for p, why in DRAFTING]
    allow = [re.compile(a) for a in allow]
    return rules, allow


def scan_text(where, text, rules, allow, hits):
    for rx, why in rules:
        for m in rx.finditer(text):
            s = max(0, m.start() - 50)
            ctx = text[s:m.end() + 50].replace("\n", " ").replace("\r", " ")
            if any(a.search(ctx) for a in allow):
                continue
            hits.append((where, why, ctx))


def scan_pdf(path, rules, allow, hits):
    try:  # PyMuPDF: complete text extraction, also inside figure XObjects
        import pymupdf as fitz
    except ImportError:
        import fitz
    doc = fitz.open(path)
    meta = doc.metadata or {}
    scan_text(f"{path} [metadata]", " | ".join(f"{k}={v}" for k, v in meta.items()), rules, allow, hits)
    xmp = doc.get_xml_metadata() or ""
    raw = open(path, "rb").read().decode("latin-1")
    for block in [xmp] + [m.group(0) for m in re.finditer(r"<x:xmpmeta.*?</x:xmpmeta>", raw, flags=re.S)]:
        scan_text(f"{path} [XMP]", block, rules, allow, hits)
    for i, page in enumerate(doc, 1):
        scan_text(f"{path} p.{i}", page.get_text() or "", rules, allow, hits)


def scan_zip(path, rules, allow, hits):
    with zipfile.ZipFile(path) as z:
        for info in z.infolist():
            scan_text(f"{path} [name]", info.filename, rules, allow, hits)
            data = z.read(info)
            if info.filename.endswith(".gz"):
                try:
                    data = gzip.decompress(data)
                except OSError:
                    pass
            text = data.decode("utf-8", errors="replace") if b"\x00" not in data[:4096] else data.decode("latin-1")
            scan_text(f"{path}:{info.filename}", text, rules, allow, hits)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf", action="append", default=[])
    ap.add_argument("--zip", action="append", default=[])
    ap.add_argument("--allow", action="append", default=[],
                    help="regex; a hit whose context matches it is a known false positive")
    ap.add_argument("--max", type=int, default=200)
    a = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rules, allow = compile_rules(a.allow + TEMPLATE_ALLOW)
    print(f"identity terms collected at run time: {sum(1 for _, w in rules if w == 'identity term')}")
    hits = []
    for p in a.pdf:
        scan_pdf(p, rules, allow, hits)
    for p in a.zip:
        scan_zip(p, rules, allow, hits)
    for where, why, ctx in hits[:a.max]:
        print(f"HIT [{why}] {where}: ...{ctx}...")
    print(f"{len(hits)} hit(s) in {len(a.pdf)} PDF(s) and {len(a.zip)} archive(s)")
    sys.exit(1 if hits else 0)


if __name__ == "__main__":
    main()
