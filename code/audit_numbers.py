#!/usr/bin/env python3
"""Match every number printed in the paper to its source.

Every numeric token of paper.tex (from \\begin{document}) and theory_appendix.tex is extracted,
after removing comments, citation/reference/label keys, lengths and table column specifications.
audit/numbers_registry.py lists claims: a regex over the whitespace-normalised text whose capture
groups each cover one printed value, and for each group a source:

  result  an expression over logged result files under --results (csv(), tot(), rx(), js())
  param   an expression over protocol/ or code/ (a setting fixed before the analysis)
  math    a mathematical constant, index or exponent
  id      an identifier: a year, version, dataset number, date or name

Checks
  coverage  every token is claimed exactly once (tokens inside theorem, lemma, proposition,
            corollary, definition and proof environments and display math count as math unless
            a claim covers them);
  value     a result or param value, scaled as specified, equals the printed value at its
            printed precision: |v - p| <= 0.5 * 10^-d, d the printed decimals.

Usage: python -I code/audit_numbers.py --results results [--out audit/number_audit_results.csv]
Exit status 1 if any token is unclaimed, any claim fails to match, or any value differs.
"""
import argparse
import bisect
import importlib.util
import json
import math
import os
import re
import sys

import numpy as np
import pandas as pd

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FILES = ["paper/paper.tex", "paper/theory_appendix.tex"]
NUM = re.compile(r"\d+(?:\{,\}\d{3})*(?:\.\d+)?|\.\d+")
MATH_ENVS = r"theorem|lemma|proposition|corollary|definition|proof|equation\*?|align\*?"

STRIP = [
    (re.compile(r"(?<!\\)%[^\n]*"), ""),                                   # comments
    (re.compile(r"\\(?:cite[pt]?|citealp|citet|cref|Cref|ref|eqref|label|input|bibliography"
                r"|bibliographystyle|includegraphics|usepackage)\*?(?:\[[^\]]*\])*\{[^}]*\}"), ""),
    (re.compile(r"\\(?:vskip|vspace|hspace)\*?\s*\{?-?[\d.]+(?:in|pt|cm|em|ex)\}?"), ""),
    (re.compile(r"\\setlength\{\\\w+\}\{[\d.]+(?:pt|cm|in|em)\}"), ""),
    (re.compile(r"\\multicolumn\{\d+\}"), r"\\multicolumn{}"),
    (re.compile(r"\\begin\{(?:tabular|minipage)\}\{[^}]*\}"), ""),
    (re.compile(r"[pm]\{[\d.]+cm\}"), ""),
    (re.compile(r"\{[\d.]+\\(?:textwidth|columnwidth|linewidth)\}"), "{}"),
    (re.compile(r"\\begin\{(?:figure|table)\*?\}\[[^\]]*\]"), ""),
    (re.compile(r"\\\\\[[\d.]+(?:pt|em|ex)\]"), r"\\\\"),
    (re.compile(r"\\(?:itemsep|parsep|topsep)\s*-?[\d.]+(?:pt|em|ex)"), ""),
    (re.compile(r"\\renewcommand\{\\arraystretch\}\{[\d.]+\}"), ""),
    (re.compile(r"\\begin\{algorithmic\}\[\d+\]"), ""),                    # line-numbering option
]


def find_tokens(norm):
    """Numeric tokens: digit runs not glued to a word (WN18RR, ICML2027), but counted after a
    control word (\\ge10, \\times10^5)."""
    out = []
    for m in NUM.finditer(norm):
        s = m.start()
        j = s
        while j > 0 and norm[j - 1].isascii() and norm[j - 1].isalpha():
            j -= 1
        if j < s and not (j > 0 and norm[j - 1] == "\\"):
            continue                      # part of a word or name
        if j == s and s > 0 and norm[s - 1] in "\\.":
            continue
        out.append((m.start(), m.end(), m.group(0)))
    return out


def blank(text, pattern, repl):
    """Apply a strip rule but keep every character offset (replace with spaces)."""
    def sub(m):
        r = m.expand(repl) if repl else ""
        return r + " " * (len(m.group(0)) - len(r))
    return pattern.sub(sub, text)


def load_text(path):
    raw = open(os.path.join(REPO, path), encoding="utf-8").read().replace("\r\n", "\n")
    start = raw.find("\\begin{document}") if path.endswith("paper.tex") else 0
    t = " " * start + raw[start:]
    for p, r in STRIP:
        t = blank(t, p, r)
    return raw, t


def normalise(t):
    """Collapse whitespace; return the normalised string and a map to original offsets."""
    out, idx = [], []
    prev_space = False
    for k, ch in enumerate(t):
        if ch.isspace():
            if not prev_space:
                out.append(" ")
                idx.append(k)
            prev_space = True
        else:
            out.append(ch)
            idx.append(k)
            prev_space = False
    return "".join(out), idx


def math_spans(t):
    spans = []
    for m in re.finditer(r"\\begin\{(%s)\}(.*?)\\end\{\1\}" % MATH_ENVS, t, flags=re.S):
        spans.append((m.start(), m.end()))
    for m in re.finditer(r"\\\[(.*?)\\\]", t, flags=re.S):
        spans.append((m.start(), m.end()))
    return spans


def parse_printed(s):
    s = s.replace("{,}", "").replace(",", "").replace("\u2212", "-").replace("$", "").strip()
    d = len(s.split(".")[1]) if "." in s else 0
    return float(s), d


class Ctx:
    """Helpers available to registry expressions."""

    def __init__(self, results):
        self.results = results
        self._cache = {}

    def _path(self, rel, root=None):
        return os.path.join(root or self.results, rel)

    def csv(self, rel):
        key = ("csv", rel)
        if key not in self._cache:
            self._cache[key] = pd.read_csv(self._path(rel), low_memory=False)
        return self._cache[key]

    def tot(self, key):
        """A value from the key/value files under derived/ (paper_totals.py, paper_derived.py)."""
        for rel in ("derived/paper_totals.csv", "derived/paper_derived.csv"):
            if os.path.exists(self._path(rel)):
                t = self.csv(rel).set_index("key").value
                if key in t.index:
                    return float(t[key])
        raise KeyError(key)

    def rx(self, rel, pattern, group=1, root=None):
        txt = open(self._path(rel, root), encoding="utf-8", errors="replace").read()
        m = re.search(pattern, txt, flags=re.S)
        if m is None:
            raise KeyError(f"pattern not found in {rel}: {pattern}")
        return m.group(group)

    def rxn(self, rel, pattern, group=1, root=None):
        """rx() as a number; thousands separators removed."""
        return float(self.rx(rel, pattern, group, root).replace(",", ""))

    def where(self, rel, **conds):
        d = self.csv(rel)
        for k, v in conds.items():
            d = d[d[k] == v]
        return d

    def at(self, rel, col, **conds):
        """The single value of column col in the row of rel matching every condition."""
        d = self.where(rel, **conds)
        if len(d) != 1:
            raise KeyError(f"{rel} {conds}: {len(d)} rows")
        return d[col].iloc[0]

    def js(self, rel, root=None):
        return json.load(open(self._path(rel, root), encoding="utf-8"))

    def repo(self, rel):
        return os.path.join(REPO, rel)

    def ns(self):
        return dict(csv=self.csv, tot=self.tot, rx=self.rx, rxn=self.rxn, where=self.where, at=self.at,
                    js=self.js, repo=self.repo, np=np, pd=pd,
                    math=math, R=self.results, REPO=REPO, float=float, int=int, len=len, abs=abs,
                    min=min, max=max, sum=sum, round=round, sorted=sorted, set=set, str=str)


def load_registry():
    spec = importlib.util.spec_from_file_location("numbers_registry",
                                                  os.path.join(REPO, "audit", "numbers_registry.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.CLAIMS


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default="results")
    ap.add_argument("--out", default=None)
    ap.add_argument("--show-unclaimed", type=int, default=400)
    a = ap.parse_args()
    results = a.results if os.path.isabs(a.results) else os.path.join(REPO, a.results)
    ctx = Ctx(results)
    claims = load_registry()

    rows, problems = [], []
    texts = {}
    for f in FILES:
        raw, t = load_text(f)
        norm, idx = normalise(t)
        line_starts = [0] + [m.end() for m in re.finditer("\n", raw)]
        tokens = find_tokens(norm)
        mspans = math_spans(t)
        texts[f] = dict(raw=raw, norm=norm, idx=idx, lines=line_starts, tokens=tokens,
                        owner=[None] * len(tokens), mspans=mspans)

    def lineno(f, pos):
        d = texts[f]
        return bisect.bisect_right(d["lines"], d["idx"][min(pos, len(d["idx"]) - 1)])

    for c in claims:
        f = c["file"]
        d = texts[f]
        hits = list(re.finditer(c["re"], d["norm"]))
        if len(hits) != c.get("count", 1):
            problems.append(("claim", f, c["re"], f"matched {len(hits)} times, expected {c.get('count', 1)}"))
            continue
        for h in hits:
            for gi, spec in enumerate(c["specs"], start=1):
                gs, ge = h.span(gi)
                gtext = h.group(gi)
                covered = [k for k, (s, e, _) in enumerate(d["tokens"]) if s >= gs and e <= ge]
                if not covered:
                    problems.append(("claim", f, c["re"], f"group {gi} '{gtext}' covers no token"))
                    continue
                for k in covered:
                    if d["owner"][k] is not None:
                        problems.append(("double", f, d["tokens"][k][2], f"line {lineno(f, d['tokens'][k][0])}"))
                    d["owner"][k] = (c, gi)
                kind = spec["kind"]
                row = dict(file=f, line=lineno(f, gs), printed=gtext, kind=kind, expr=spec.get("expr", ""),
                           note=c.get("note", ""), source_value="", ok=True)
                if kind in ("result", "param"):
                    try:
                        v = eval(spec["expr"], {"__builtins__": {}, **ctx.ns()})
                        if spec.get("str"):
                            ok = str(v) == gtext
                            row["source_value"] = str(v)
                        else:
                            v = float(v) * spec.get("scale", 1.0)
                            if spec.get("abs"):
                                v = abs(v)
                            p, dec = parse_printed(gtext)
                            if spec.get("abs"):
                                p = abs(p)
                            tol = 0.5 * 10 ** (-dec) + 1e-9 * max(1.0, abs(p))
                            ok = abs(v - p) <= tol
                            row["source_value"] = repr(v)
                        row["ok"] = bool(ok)
                    except Exception as e:  # noqa: BLE001
                        row["ok"] = False
                        row["source_value"] = f"ERROR {type(e).__name__}: {e}"
                    if not row["ok"]:
                        problems.append(("value", f, gtext, f"line {row['line']}: {row['source_value']} ({spec['expr']})"))
                rows.append(row)

    unclaimed = []
    for f, d in texts.items():
        for k, (s, e, tok) in enumerate(d["tokens"]):
            if d["owner"][k] is not None:
                continue
            orig = d["idx"][s]
            if any(a0 <= orig < a1 for a0, a1 in d["mspans"]):
                rows.append(dict(file=f, line=lineno(f, s), printed=tok, kind="math (environment)", expr="",
                                 note="", source_value="", ok=True))
                continue
            unclaimed.append((f, lineno(f, s), tok, d["norm"][max(0, s - 45):e + 25]))

    # Figure legends. make_figures_v2.py writes the pairs it draws in panel C of fig1_overview to
    # derived/exp_fig2c_pairs.csv; the legend counts must equal the identification-table totals,
    # and the legend's "none reordered" must hold.
    fp = os.path.join(results, "derived", "exp_fig2c_pairs.csv")
    if not os.path.exists(fp):
        problems.append(("figure", "fig1_overview", "panel C", f"missing {fp}: run make_figures_v2.py"))
    else:
        P = pd.read_csv(fp)
        strict = P.d_att.abs() > 1e-12
        cert, rev = P.certified.astype(bool), P.reordered.astype(bool) & strict
        legend = [("table2.pairs", len(P)), ("table2.L0", int(cert.sum())), ("table2.reversed", int(rev.sum()))]
        for key, v in legend:
            try:
                want = ctx.tot(key)
                ok = abs(want - v) < 0.5
            except KeyError:
                want, ok = float("nan"), False
            rows.append(dict(file="paper/figs/fig1_overview.pdf", line=0, printed=str(v), kind="figure",
                             expr=f"tot('{key}')", note="panel C legend", source_value=repr(want), ok=ok))
            if not ok:
                problems.append(("figure", "fig1_overview", f"panel C {key}", f"legend {v}, table {want}"))
        n_cr = int((cert & rev).sum())
        rows.append(dict(file="paper/figs/fig1_overview.pdf", line=0, printed="0", kind="figure",
                         expr="certified & reordered", note="panel C legend: none reordered",
                         source_value=str(n_cr), ok=n_cr == 0))
        if n_cr:
            problems.append(("figure", "fig1_overview", "panel C", f"{n_cr} certified pairs reordered"))

    out = a.out or os.path.join(REPO, "audit", f"number_audit_{os.path.basename(os.path.normpath(results))}.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    R = pd.DataFrame(rows)
    R.to_csv(out, index=False)
    kinds = R.kind.value_counts().to_dict() if len(R) else {}
    n_text = int((R.kind != "figure").sum()) if len(R) else 0
    print(f"tokens: {sum(len(d['tokens']) for d in texts.values())}; claimed or classified: {n_text}; "
          f"unclaimed: {len(unclaimed)}; problems: {len(problems)}")
    print("by kind:", kinds)
    for p in problems:
        print("PROBLEM", *p)
    for u in unclaimed[:a.show_unclaimed]:
        print(f"UNCLAIMED {u[0]}:{u[1]}: {u[2]!r:>10}  | {u[3]}")
    print("wrote", out)
    sys.exit(1 if (unclaimed or problems) else 0)


if __name__ == "__main__":
    main()
