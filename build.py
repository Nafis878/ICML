#!/usr/bin/env python3
"""One-command build.

    python -I build.py paper     derived values -> figures -> pdflatex/bibtex x3 -> checks
    python -I build.py audit     derived values -> figures -> number audit (every number in the text)
    python -I build.py archive   supplementary archive -> release scan (PDF and archive)
    python -I build.py all       paper, audit, archive

Options: --results DIR (default results; use results_rerun to build from a fresh rerun).
TeX: pdflatex and bibtex from PATH, or from the directory in the environment variable TEXBIN.
Checks after `paper`: no undefined references or citations, no overfull boxes, no \\PENDING,
no Type 3 fonts, main text (up to the Conclusion) at most 8 pages.
"""
import argparse
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
PAPER = os.path.join(ROOT, "paper")
PY = [sys.executable, "-I"]
MAIN_PAGES = 8


def run(cmd, cwd=ROOT, check=True):
    print("+", " ".join(os.path.relpath(c, ROOT) if os.path.isabs(c) and c.startswith(ROOT) else c for c in cmd),
          flush=True)
    r = subprocess.run(cmd, cwd=cwd)
    if check and r.returncode != 0:
        sys.exit(f"build: step failed with exit {r.returncode}")
    return r.returncode


def tex(tool):
    d = os.environ.get("TEXBIN")
    exe = shutil.which(tool, path=d) if d else shutil.which(tool)
    if not exe:
        sys.exit(f"build: {tool} not found (put it on PATH or set TEXBIN)")
    return exe


def derived(results):
    for s in ("board_pairs.py", "paper_totals.py", "paper_derived.py"):
        run(PY + [os.path.join(ROOT, "code", s), "--results", results])


def figures(results, figdir):
    run(PY + [os.path.join(ROOT, "code", "make_figures_v2.py"), results, figdir])
    run(PY + [os.path.join(ROOT, "code", "fig_method.py"), figdir])


def latex():
    pdflatex, bibtex = tex("pdflatex"), tex("bibtex")
    args = [pdflatex, "-interaction=nonstopmode", "-halt-on-error", "paper.tex"]
    run(args, cwd=PAPER)
    run([bibtex, "paper"], cwd=PAPER)
    run(args, cwd=PAPER)
    run(args, cwd=PAPER)


def check_paper():
    problems = []
    log = open(os.path.join(PAPER, "paper.log"), encoding="latin-1").read()
    for pat, what in [(r"LaTeX Warning: (?:Reference|Citation) `[^']+' .*undefined", "undefined reference"),
                      (r"There were undefined references", "undefined references"),
                      (r"Overfull \\[hv]box[^\n]*", "overfull box"),
                      (r"LaTeX Warning: Label `[^']+' multiply defined", "duplicate label")]:
        problems += [f"{what}: {m.group(0)[:120]}" for m in re.finditer(pat, log)]
    blg = os.path.join(PAPER, "paper.blg")
    if os.path.exists(blg):
        problems += [f"bibtex: {l.strip()}" for l in open(blg, encoding="latin-1") if l.startswith(("Warning--", "I didn't find"))]
    for f in ("paper.tex", "theory_appendix.tex"):
        txt = open(os.path.join(PAPER, f), encoding="utf-8").read()
        body = re.sub(r"(?<!\\)%[^\n]*", "", txt)
        body = body[body.find("\\begin{document}"):] if f == "paper.tex" else body
        if "\\PENDING{" in body:
            problems.append(f"\\PENDING left in {f}")
    try:
        import pymupdf as fitz
    except ImportError:
        import fitz
    doc = fitz.open(os.path.join(PAPER, "paper.pdf"))
    t3 = {f[3] for p in doc for f in p.get_fonts() if f[2] == "Type3"}
    if t3:
        problems.append(f"Type 3 fonts: {sorted(t3)}")
    main_end = None
    for i, p in enumerate(doc, 1):
        hit = p.search_for("Software and Data")
        if hit and i > 1:
            main_end = i if hit[0].y0 > 90 else i - 1
            break
    if main_end is None:
        problems.append("could not find the end of the main text ('Software and Data')")
    elif main_end > MAIN_PAGES:
        problems.append(f"main text runs to page {main_end} (limit {MAIN_PAGES})")
    print(f"paper.pdf: {len(doc)} pages; main text ends on page {main_end}")
    for p in problems:
        print("CHECK FAILED", p)
    if problems:
        sys.exit("build: paper checks failed")
    print("paper checks passed")


def audit(results):
    run(PY + [os.path.join(ROOT, "code", "audit_numbers.py"), "--results", results])


def archive():
    run(PY + [os.path.join(ROOT, "code", "make_archive.py")])
    run(PY + [os.path.join(ROOT, "code", "scan_release.py"), "--pdf", os.path.join(PAPER, "paper.pdf"),
              "--zip", os.path.join(ROOT, "submission", "supplementary_code.zip")])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("target", choices=["paper", "audit", "archive", "all"])
    ap.add_argument("--results", default="results")
    a = ap.parse_args()
    results = a.results if os.path.isabs(a.results) else os.path.join(ROOT, a.results)
    figdir = os.path.join(PAPER, "figs") if os.path.basename(results) == "results" else os.path.join(results, "figs")
    if a.target in ("paper", "audit", "all"):
        derived(results)
        figures(results, figdir)
    if a.target in ("paper", "all"):
        if figdir != os.path.join(PAPER, "figs"):
            sys.exit("build: the paper is built from results/ only (figures of a rerun go to <rerun>/figs)")
        latex()
        check_paper()
    if a.target in ("audit", "all"):
        audit(results)
    if a.target in ("archive", "all"):
        archive()


if __name__ == "__main__":
    main()
