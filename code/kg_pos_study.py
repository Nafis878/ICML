#!/usr/bin/env python
"""E37: WN18RR link prediction is scored on candidates that cannot be the answer.

Rule (audited, not assumed). Every WN18RR relation is a WordNet 3.0 pointer type. For each
relation we read, from the *whole* WordNet database, the (head POS, tail POS) pairs that its
pointer type ever connects. A candidate whose POS pair is not among them cannot be the answer
for that query: the triple would not be a WordNet pointer of that type. The rule is derived from
the source database (all pointers), checked on every WN18RR triple, and fixed before any model
is scored: Category I if no triple violates it.

Models: the released LibKGE checkpoints of Ruffinelli et al. (ICLR 2020) for RESCAL, TransE,
DistMult, ComplEx, ConvE and RotatE, loaded with a restricted loader (kg_legacy_load.py); the
scorers re-implement LibKGE's formulas. Evaluation follows LibKGE: filtered ranking (train,
valid and test), both directions, rank = #greater + (#ties incl. itself) // 2 + 1.

Outputs (results/kg/):
  exp_R_kg_rule.csv        per relation: pointer symbol, coverage, allowed POS pairs, violations
  exp_R_kg_queries.csv.gz  per model and query: counts above the truth on feasible/infeasible
  exp_R_kg_metrics.csv     reported vs POS-constrained MRR, Hits@k, MR, pooled AUC (+ reproduction)
  exp_R_kg_pairs.csv       per metric and pair: deltas, bootstrap CIs, Holm, reversal flags
  exp_R_kg_relations.csv   per relation: rho and share of each model's errors on infeasible candidates
  exp_R_kg_disagree.csv    pairwise disagreement on the determined block (for Theorem 4.4)
  exp_R_kg_certificates.csv certificates on the pooled AUC from published scores / disclosures
  exp_R_kg_rankmetric_bounds.csv identified intervals of honest MRR / Hits@k from published values
  exp_R_kg_rankmetric_pairs.csv  per metric and pair: is the published order shown not identified
"""
import argparse
import itertools
import math
import os
import re
import sys
import time

import numpy as np
import pandas as pd
import torch

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import kg_legacy_load  # noqa: E402
from supportaudit import certify  # noqa: E402

POS = ["n", "v", "a", "r"]
MODELS = ["rescal", "transe", "distmult", "complex", "conve", "rotate"]
PUBLISHED = {  # LibKGE README, WN18RR test (filtered): MRR, Hits@1, Hits@3, Hits@10
    "rescal": (0.467, 0.439, 0.480, 0.517), "transe": (0.228, 0.053, 0.368, 0.520),
    "distmult": (0.452, 0.413, 0.466, 0.530), "complex": (0.475, 0.438, 0.490, 0.547),
    "conve": (0.442, 0.411, 0.451, 0.504), "rotate": (0.478, 0.439, 0.494, 0.553),
}


def norm_pos(c):
    return "a" if c == "s" else c


# ------------------------------------------------------------------ WordNet and the rule
def read_wordnet(dictdir):
    syn = {}
    for fname, fpos in (("data.noun", "n"), ("data.verb", "v"), ("data.adj", "a"), ("data.adv", "r")):
        with open(os.path.join(dictdir, fname), encoding="latin-1") as f:
            for line in f:
                if line.startswith("  "):
                    continue
                body = line.split(" | ", 1)[0].split()
                off, wcnt = body[0], int(body[3], 16)
                words = [re.sub(r"\(.*\)$", "", body[4 + 2 * i]).lower() for i in range(wcnt)]
                k = 4 + 2 * wcnt
                pcnt = int(body[k])
                k += 1
                ptrs = []
                for _ in range(pcnt):
                    ptrs.append((body[k], body[k + 1], norm_pos(body[k + 2])))
                    k += 4
                syn[(off, fpos)] = (words, ptrs)
    return syn


def read_split(folder, name):
    with open(os.path.join(folder, name + ".txt"), encoding="utf-8") as f:
        return [tuple(l.rstrip("\n").split("\t")) for l in f if l.strip()]


def entity_ids(splits):
    """LibKGE preprocessing: dense ids in order of first appearance (train, valid, test; S then O)."""
    ent, rel = {}, {}
    for name in ("train", "valid", "test"):
        for s, p, o in splits[name]:
            if s not in ent:
                ent[s] = len(ent)
            if p not in rel:
                rel[p] = len(rel)
            if o not in ent:
                ent[o] = len(ent)
    return ent, rel


def assign_pos(ent, names, syn, triples=()):
    """POS of each WN18RR entity (a WordNet 3.0 synset offset). An offset that starts a synset in
    one data file only is unambiguous; otherwise the entity's name decides, and if it has no name,
    the candidate synset whose pointers realise all of the entity's triples (it identifies the
    synset; the relation rule is not used)."""
    pos, report = {}, dict(unique=0, by_name=0, by_pointers=0, ambiguous=0, missing=0, name_mismatch=0)
    pending = []
    for off in ent:
        cands = [p for p in POS if (off, p) in syn]
        nm = names.get(off, "").lower()
        if len(cands) == 1:
            pos[off] = cands[0]
            report["unique"] += 1
            if nm and nm not in syn[(off, cands[0])][0]:
                report["name_mismatch"] += 1
        elif len(cands) > 1:
            m = [p for p in cands if nm in syn[(off, p)][0]]
            if len(m) == 1:
                pos[off] = m[0]
                report["by_name"] += 1
            else:
                pending.append((off, cands))
        else:
            report["missing"] += 1
    for off, cands in pending:
        mine = [(s, o) for s, _, o in triples if off in (s, o)]
        ok = []
        for p in cands:
            def linked(other):
                if other not in pos:
                    return False
                fwd = any(t == other and tp == pos[other] for _, t, tp in syn[(off, p)][1])
                bwd = any(t == off and tp == p for _, t, tp in syn[(other, pos[other])][1])
                return fwd or bwd
            if mine and all(linked(o if s == off else s) for s, o in mine):
                ok.append(p)
        if len(ok) == 1:
            pos[off] = ok[0]
            report["by_pointers"] += 1
        else:
            report["ambiguous"] += 1
    return pos, report


def pos_sets(ent, syn):
    """WN18RR ids are bare synset offsets, and 232 offsets start a synset in two POS files; some
    ids merge two synsets. Conservatively, an entity may be any POS whose file has its offset."""
    return {off: {p for p in POS if (off, p) in syn} for off in ent}


def _compatible(ps, po, pairs):
    return any((a, b) in pairs for a in ps for b in po)


def build_rule(splits, pset, syn):
    """Per relation: the pointer symbol and direction that realise its triples, and the POS pairs
    that symbol ever connects anywhere in WordNet 3.0. A triple violates the rule iff no POS pair
    of its two (possibly merged) entities is allowed."""
    all_triples = [t for n in ("train", "valid", "test") for t in splits[n]]
    rels = sorted({p for _, p, _ in all_triples})
    out, allowed = [], {}
    for r in rels:
        tr = [(s, o) for s, p, o in all_triples if p == r]
        cnt = {}
        for s, o in tr:
            found = set()
            for ps in pset[s]:
                for sym, toff, tpos in syn[(s, ps)][1]:
                    if toff == o and tpos in pset[o]:
                        found.add(("fwd", sym))
            for po in pset[o]:
                for sym, toff, tpos in syn[(o, po)][1]:
                    if toff == s and tpos in pset[s]:
                        found.add(("bwd", sym))
            for f in found:
                cnt[f] = cnt.get(f, 0) + 1
        (direction, sym), cov = max(cnt.items(), key=lambda kv: (kv[1], kv[0][0] == "fwd"))
        pairs = set()
        for (off, fpos), (_, ptrs) in syn.items():
            for psym, toff, tpos in ptrs:
                if psym == sym:
                    pairs.add((fpos, tpos) if direction == "fwd" else (tpos, fpos))
        allowed[r] = pairs
        single = {(next(iter(pset[s])), next(iter(pset[o]))) for s, p, o in splits["train"]
                  if p == r and len(pset[s]) == 1 and len(pset[o]) == 1}
        row = dict(relation=r, symbol=sym, direction=direction, triples=len(tr), covered=cov,
                   allowed=" ".join(sorted(a + b for a, b in pairs)),
                   train_pairs_unambiguous=" ".join(sorted(a + b for a, b in single)))
        for n in ("train", "valid", "test"):
            sp = [(s, o) for s, p, o in splits[n] if p == r]
            row[f"n_{n}"] = len(sp)
            row[f"viol_db_{n}"] = sum(not _compatible(pset[s], pset[o], pairs) for s, o in sp)
            if n != "train":  # alternative rule learned from train only (Category III check)
                row[f"viol_trainrule_{n}"] = sum(not _compatible(pset[s], pset[o], single) for s, o in sp)
        out.append(row)
    return pd.DataFrame(out), allowed


# ------------------------------------------------------------------ models
class KGModel:
    def __init__(self, name, path):
        ck = kg_legacy_load.load(path)
        sd = ck["model"][0]
        opts = ck["config"].__dict__["options"]
        self.name = name
        self.reciprocal = opts["model"] == "reciprocal_relations_model"
        pre = "_base_model." if self.reciprocal else ""
        emb = "embeddings" if pre + "_entity_embedder.embeddings.weight" in sd else "_embeddings"  # LibKGE renamed it
        self.E = sd[f"{pre}_entity_embedder.{emb}.weight"].float()
        self.R = sd[f"{pre}_relation_embedder.{emb}.weight"].float()
        self.opts = opts
        self.sd = sd
        if name in ("transe", "rotate"):
            self.l_norm = float(opts[name]["l_norm"])
        if name == "conve":
            self._build_conve(sd, pre, opts)
        self.num_rel = None

    def _build_conve(self, sd, pre, opts):
        c = opts["conve"]
        self.emb_dim = self.E.shape[1] - 1
        ar = c["2D_aspect_ratio"]
        self.h = int(round(math.sqrt(self.emb_dim / ar)))
        self.w = self.h * ar
        assert self.h * self.w == self.emb_dim, (self.h, self.w, self.emb_dim)
        fs, st, pad = c["filter_size"], c["stride"], c["padding"]
        sk = pre + "_scorer."
        conv_w = sd[sk + "convolution.weight"]
        self.conv = torch.nn.Conv2d(1, conv_w.shape[0], (fs, fs), stride=st, padding=pad,
                                    bias=(sk + "convolution.bias") in sd)
        self.conv.weight.data = conv_w.float()
        if self.conv.bias is not None:
            self.conv.bias.data = sd[sk + "convolution.bias"].float()
        self.bn1 = torch.nn.BatchNorm2d(conv_w.shape[0], affine=False)
        self.bn2 = torch.nn.BatchNorm1d(self.emb_dim, affine=False)
        for bn, key in ((self.bn1, "bn1"), (self.bn2, "bn2")):
            bn.running_mean.data = sd[sk + key + ".running_mean"].float()
            bn.running_var.data = sd[sk + key + ".running_var"].float()
        pw = sd[sk + "projection.weight"].float()
        self.proj = torch.nn.Linear(pw.shape[1], pw.shape[0])
        self.proj.weight.data = pw
        self.proj.bias.data = sd[sk + "projection.bias"].float()
        for m in (self.conv, self.bn1, self.bn2, self.proj):
            m.eval()

    @torch.no_grad()
    def _sp(self, s, p):
        """Scores of all entities as objects for (s, p, ?) with LibKGE's sp_ combine."""
        E, n = self.E, self.name
        se, pe = E[s], self.R[p]
        if n == "rescal":
            d = E.shape[1]
            return torch.bmm(se.unsqueeze(1), pe.view(-1, d, d)).squeeze(1) @ E.T
        if n == "distmult":
            return (se * pe) @ E.T
        if n == "transe":
            return -torch.cdist(se + pe, E, p=self.l_norm, compute_mode="donot_use_mm_for_euclid_dist")
        if n == "rotate":
            s_re, s_im = se.chunk(2, dim=1)
            p_re, p_im = torch.cos(pe), torch.sin(pe)
            a_re, a_im = s_re * p_re - s_im * p_im, s_re * p_im + s_im * p_re
            o_re, o_im = E.chunk(2, dim=1)
            if self.l_norm != 2.0:
                raise NotImplementedError("RotatE scorer implemented for l_norm = 2")
            # || |a - o| ||_2 over complex coordinates = Euclidean distance of [re, im]
            return -torch.cdist(torch.cat([a_re, a_im], 1), torch.cat([o_re, o_im], 1), p=2.0,
                                compute_mode="donot_use_mm_for_euclid_dist")
        if n == "complex":
            p_re, p_im = pe.chunk(2, dim=1)
            o_re, o_im = E.chunk(2, dim=1)
            s_all = torch.cat((se, se), dim=1)
            r_all = torch.cat((p_re, pe, -p_im), dim=1)
            o_all = torch.cat((E, o_im, o_re), dim=1)
            return (s_all * r_all) @ o_all.T
        if n == "conve":
            b = se.shape[0]
            s2 = se[:, 1:].view(-1, 1, self.h, self.w)
            p2 = pe[:, 1:].view(-1, 1, self.h, self.w)
            x = torch.cat([s2, p2], 2)
            x = torch.relu(self.bn1(self.conv(x))).view(b, -1)
            x = torch.relu(self.bn2(self.proj(x)))
            return x @ E[:, 1:].T + E[:, 0]
        raise ValueError(n)

    @torch.no_grad()
    def _po_complex(self, p, o):
        """ComplEx (not reciprocal): scores of all entities as subjects for (?, p, o)."""
        E = self.E
        pe, oe = self.R[p], E[o]
        p_re, p_im = pe.chunk(2, dim=1)
        o_re, o_im = oe.chunk(2, dim=1)
        s_all = torch.cat((E, E), dim=1)
        r_all = torch.cat((p_re, pe, -p_im), dim=1)
        o_all = torch.cat((oe, o_im, o_re), dim=1)
        return (r_all * o_all) @ s_all.T

    def score(self, anchor, rel, direction, num_rel):
        """direction 'o': rank objects for (anchor, rel, ?); 's': rank subjects for (?, rel, anchor)."""
        a = torch.as_tensor(anchor)
        r = torch.as_tensor(rel)
        if direction == "o":
            return self._sp(a, r)
        if self.reciprocal:
            return self._sp(a, r + num_rel)
        if self.name == "complex":
            return self._po_complex(r, a)
        raise ValueError("non-reciprocal head scoring only implemented for ComplEx")


# ------------------------------------------------------------------ scoring stage
def score_stage(args):
    folder = os.path.join(args.data, "wnrr", "wnrr")
    splits = {n: read_split(folder, n) for n in ("train", "valid", "test")}
    names = dict(l.rstrip("\n").split("\t", 1) for l in open(os.path.join(folder, "entity_strings.del"), encoding="utf-8"))
    ent, rel = entity_ids(splits)
    syn = read_wordnet(os.path.join(args.data, "wndb", "dict"))
    pos, rep = assign_pos(ent, names, syn, [t for n in ("train", "valid", "test") for t in splits[n]])
    pset = pos_sets(ent, syn)
    rep["multi_pos_offsets"] = sum(len(v) > 1 for v in pset.values())
    print("entities", len(ent), "relations", len(rel), "POS assignment", rep, flush=True)
    if any(len(v) == 0 for v in pset.values()):
        raise SystemExit("an entity offset is not a WordNet 3.0 synset: refusing to build a rule")
    rule, allowed = build_rule(splits, pset, syn)
    os.makedirs(args.out, exist_ok=True)
    rule.to_csv(os.path.join(args.out, "exp_R_kg_rule.csv"), index=False)
    print(rule.to_string(), flush=True)
    if int(rule[["viol_db_train", "viol_db_valid", "viol_db_test"]].sum().sum()) > 0:
        print("WARNING: the database rule is violated by some triples; see exp_R_kg_rule.csv", flush=True)

    n_ent, n_rel = len(ent), len(rel)
    # 4-bit POS masks (n, v, a, r) per entity
    mask_arr = np.array([sum(1 << POS.index(p) for p in pset[e]) for e in sorted(ent, key=ent.get)])
    # filters: all known answers (train + valid + test)
    from collections import defaultdict
    known_o, known_s = defaultdict(set), defaultdict(set)
    for n in ("train", "valid", "test"):
        for s, p, o in splits[n]:
            known_o[(ent[s], rel[p])].add(ent[o])
            known_s[(rel[p], ent[o])].add(ent[s])
    inv_rel = {v: k for k, v in rel.items()}
    test = np.array([(ent[s], rel[p], ent[o]) for s, p, o in splits["test"]])
    queries = []  # (triple index, direction, anchor, rel, target)
    for i, (s, p, o) in enumerate(test):
        queries.append((i, "o", s, p, o))
        queries.append((i, "s", o, p, s))
    # feasibility per (direction, rel, anchor POS mask): a candidate is feasible iff some POS of
    # the anchor and some POS of the candidate form an allowed pair
    feas = {}

    def feasible(d, r_id, amask):
        key = (d, r_id, amask)
        if key not in feas:
            pairs = allowed[inv_rel[r_id]]
            ok = 0
            for ap in range(4):
                if amask >> ap & 1:
                    for (a, b) in pairs:
                        if d == "o" and a == POS[ap]:
                            ok |= 1 << POS.index(b)
                        if d == "s" and b == POS[ap]:
                            ok |= 1 << POS.index(a)
            feas[key] = torch.as_tensor((mask_arr & ok) != 0)
        return feas[key]

    models = [m for m in MODELS if m in args.models]
    loaded = {}
    for m in models:
        t0 = time.time()
        loaded[m] = KGModel(m, os.path.join(args.data, "raw", f"wnrr-{m}.pt"))
        print(f"loaded {m} ({time.time() - t0:.0f}s): E {tuple(loaded[m].E.shape)} R {tuple(loaded[m].R.shape)}", flush=True)

    rows = []
    dis = {(a, b): 0.0 for a, b in itertools.combinations(models, 2)}
    dis_n = 0
    bs = args.batch
    for start in range(0, len(queries), bs):
        chunk = queries[start:start + bs]
        for direction in ("o", "s"):
            sub = [q for q in chunk if q[1] == direction]
            if not sub:
                continue
            anchors = np.array([q[2] for q in sub])
            rels = np.array([q[3] for q in sub])
            targets = np.array([q[4] for q in sub])
            # masks: filtered (other known answers), infeasible, feasible
            filt = torch.zeros(len(sub), n_ent, dtype=torch.bool)
            infe = torch.zeros(len(sub), n_ent, dtype=torch.bool)
            for k, (_, d, a, r, t) in enumerate(sub):
                known = known_o[(a, r)] if d == "o" else known_s[(r, a)]
                idx = [x for x in known if x != t]
                if idx:
                    filt[k, idx] = True
                infe[k] = ~feasible(d, r, int(mask_arr[a]))
            tgt = torch.as_tensor(targets)
            if bool(infe[torch.arange(len(sub)), tgt].any()):
                raise SystemExit("a true answer is POS-infeasible: rule is not exact")
            not_self = torch.ones(len(sub), n_ent, dtype=torch.bool)
            not_self[torch.arange(len(sub)), tgt] = False
            cand = ~filt & not_self
            m_inf = cand & infe
            m_feas = cand & ~infe
            above = {}
            for m in models:
                sc = loaded[m].score(anchors, rels, direction, n_rel)
                sc = torch.nan_to_num(sc, nan=-float("inf"))
                true = sc[torch.arange(len(sub)), tgt].unsqueeze(1)
                gt = sc > true
                eq = sc == true
                kernel = gt.float() + 0.5 * eq.float()  # pooled-AUC count of a candidate above the truth
                above[m] = kernel
                k_f, e_f = (gt & m_feas).sum(1), (eq & m_feas).sum(1)
                k_i, e_i = (gt & m_inf).sum(1), (eq & m_inf).sum(1)
                n_f, n_i = m_feas.sum(1), m_inf.sum(1)
                # diagnostic: is the query's own anchor entity ranked above the truth, and is it
                # a POS-impossible candidate?
                anc = torch.as_tensor(anchors)
                ar = torch.arange(len(sub))
                anchor_above = (gt[ar, anc] & cand[ar, anc]).tolist()
                anchor_inf = m_inf[ar, anc].tolist()
                best_other = sc.clone()
                best_other[~cand] = -float("inf")
                top_is_anchor = (best_other.argmax(1) == anc).tolist()
                for k, q in enumerate(sub):
                    rows.append((m, q[0], direction, inv_rel[q[3]], int(k_f[k]), int(e_f[k]), int(k_i[k]),
                                 int(e_i[k]), int(n_f[k]), int(n_i[k]), bool(anchor_above[k]),
                                 bool(anchor_inf[k]), bool(top_is_anchor[k])))
            for a, b in dis:
                dis[(a, b)] += float(((above[a] - above[b]).abs() * m_inf).sum())
            dis_n += int(m_inf.sum())
        if (start // bs) % 5 == 0:
            print(f"  queries {min(start + bs, len(queries))}/{len(queries)}", flush=True)
    q = pd.DataFrame(rows, columns=["model", "triple", "direction", "relation", "k_f", "e_f", "k_i", "e_i",
                                    "n_f", "n_i", "anchor_above", "anchor_infeasible", "top_is_anchor"])
    q.to_csv(os.path.join(args.out, "exp_R_kg_queries.csv.gz"), index=False)
    d = pd.DataFrame([dict(i=a, j=b, disagree=v, n_det_pairs=dis_n, D=v / dis_n) for (a, b), v in dis.items()])
    d.to_csv(os.path.join(args.out, "exp_R_kg_disagree.csv"), index=False)
    print("scored", len(q), "query rows", flush=True)


# ------------------------------------------------------------------ analysis stage
def add_ranks(q):
    q = q.copy()
    # LibKGE rounded mean rank: #greater + (#ties incl. the truth) // 2, plus one
    q["rank_rep"] = 1 + q.k_f + q.k_i + (q.e_f + q.e_i + 1) // 2
    q["rank_hon"] = 1 + q.k_f + (q.e_f + 1) // 2
    return q


def per_triple(q, model):
    """Per test triple sums over its two queries: RR, hits, rank, pooled-AUC counts."""
    s = q[q.model == model]
    g = s.groupby("triple")
    out = pd.DataFrame({
        "rr_rep": g.apply(lambda x: (1.0 / x.rank_rep).sum(), include_groups=False),
        "rr_hon": g.apply(lambda x: (1.0 / x.rank_hon).sum(), include_groups=False),
    })
    for k in (1, 3, 10):
        out[f"h{k}_rep"] = g.rank_rep.apply(lambda r: (r <= k).sum())
        out[f"h{k}_hon"] = g.rank_hon.apply(lambda r: (r <= k).sum())
    out["rank_rep"] = g.rank_rep.sum()
    out["rank_hon"] = g.rank_hon.sum()
    out["above_f"] = g.apply(lambda x: (x.k_f + 0.5 * x.e_f).sum(), include_groups=False)
    out["above_i"] = g.apply(lambda x: (x.k_i + 0.5 * x.e_i).sum(), include_groups=False)
    out["n_f"] = g.n_f.sum()
    out["n_i"] = g.n_i.sum()
    return out.sort_index()


def metric_values(t, idx=None):
    """Metrics from per-triple sums (optionally on a bootstrap index). Two queries per triple."""
    if idx is not None:
        t = t.iloc[idx]
    nq = 2 * len(t)
    v = {}
    for side in ("rep", "hon"):
        v[f"MRR_{side}"] = t[f"rr_{side}"].sum() / nq
        for k in (1, 3, 10):
            v[f"H{k}_{side}"] = t[f"h{k}_{side}"].sum() / nq
        v[f"MR_{side}"] = t[f"rank_{side}"].sum() / nq
    nf, ni = t.n_f.sum(), t.n_i.sum()
    af, ai = t.above_f.sum(), t.above_i.sum()
    v["AUC_rep"] = 1 - (af + ai) / (nf + ni)
    v["AUC_hon"] = 1 - af / nf
    v["AUC_det"] = 1 - ai / ni
    v["rho"] = ni / (nf + ni)
    return v


def holm(p):
    p = np.asarray(p, float)
    order = np.argsort(p)
    adj = np.empty_like(p)
    running = 0.0
    m = len(p)
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        adj[i] = min(1.0, running)
    return adj


def analyse_stage(args):
    q = add_ranks(pd.read_csv(os.path.join(args.out, "exp_R_kg_queries.csv.gz")))
    models = [m for m in MODELS if m in set(q.model)]
    T = {m: per_triple(q, m) for m in models}
    # ---- metrics and reproduction
    met = []
    for m in models:
        v = metric_values(T[m])
        pub = PUBLISHED[m]
        qm = q[q.model == m]
        if "top_is_anchor" in qm:
            v.update(top_is_anchor=qm.top_is_anchor.mean(),
                     top_is_infeasible_anchor=(qm.top_is_anchor & qm.anchor_infeasible).mean(),
                     anchor_above_truth=qm.anchor_above.mean())
        v.update(model=m, pub_MRR=pub[0], pub_H1=pub[1], pub_H3=pub[2], pub_H10=pub[3],
                 err_err_on_infeasible=(q[q.model == m].k_i + 0.5 * q[q.model == m].e_i).sum()
                 / (q[q.model == m][["k_f", "k_i"]].sum().sum() + 0.5 * q[q.model == m][["e_f", "e_i"]].sum().sum()))
        met.append(v)
    met = pd.DataFrame(met)
    met.to_csv(os.path.join(args.out, "exp_R_kg_metrics.csv"), index=False)
    print(met.round(4).to_string(), flush=True)

    # ---- pairs: bootstrap over test triples (both queries of a triple move together)
    rng = np.random.default_rng(20270122)
    n = len(next(iter(T.values())))
    boots = [rng.integers(0, n, n) for _ in range(args.boot)]
    keys = ["MRR", "H10", "MR", "AUC"]
    bv = {m: [metric_values(T[m], b) for b in boots] for m in models}
    pv = {m: metric_values(T[m]) for m in models}
    rows = []
    for key in keys:
        sign = -1 if key == "MR" else 1  # higher is better after sign
        for a, b in itertools.combinations(models, 2):
            r = dict(metric=key, i=a, j=b)
            for side in ("rep", "hon"):
                d0 = sign * (pv[a][f"{key}_{side}"] - pv[b][f"{key}_{side}"])
                db = np.array([sign * (bv[a][k][f"{key}_{side}"] - bv[b][k][f"{key}_{side}"]) for k in range(args.boot)])
                r[f"d_{side}"] = d0
                r[f"lo_{side}"], r[f"hi_{side}"] = np.quantile(db, [0.025, 0.975])
                r[f"p_{side}"] = min(1.0, 2 * min((db <= 0).mean(), (db >= 0).mean()) + 1.0 / args.boot)
            rows.append(r)
    pairs = pd.DataFrame(rows)
    for key in keys:
        msk = pairs.metric == key
        for side in ("rep", "hon"):
            pairs.loc[msk, f"holm_{side}"] = holm(pairs.loc[msk, f"p_{side}"])
    pairs["share_of_gap_from_det"] = (pairs.d_rep - pairs.d_hon) / pairs.d_rep
    pairs["reversed"] = np.sign(pairs.d_rep) * np.sign(pairs.d_hon) < 0
    pairs["rev_rep_sig"] = pairs.reversed & (pairs.holm_rep < 0.05)
    pairs["rev_both_sig"] = pairs.rev_rep_sig & (pairs.holm_hon < 0.05)
    pairs.to_csv(os.path.join(args.out, "exp_R_kg_pairs.csv"), index=False)
    summ = pairs.groupby("metric").agg(pairs=("i", "size"), reversed=("reversed", "sum"),
                                       rev_rep_sig=("rev_rep_sig", "sum"), rev_both_sig=("rev_both_sig", "sum"))
    print(summ.to_string(), flush=True)
    for key in keys:
        sign = -1 if key == "MR" else 1
        rep = sorted(models, key=lambda m: -sign * pv[m][f"{key}_rep"])
        hon = sorted(models, key=lambda m: -sign * pv[m][f"{key}_hon"])
        print(f"{key}: reported {rep}\n{' ' * len(key)}  honest   {hon}", flush=True)

    # ---- per relation
    rel = []
    for (m, r), s in q.groupby(["model", "relation"]):
        err = (s.k_f + s.k_i + 0.5 * (s.e_f + s.e_i)).sum()
        rel.append(dict(model=m, relation=r, queries=len(s), rho=s.n_i.sum() / (s.n_i + s.n_f).sum(),
                        share_err_infeasible=(s.k_i + 0.5 * s.e_i).sum() / err if err else np.nan,
                        MRR_rep=(1 / s.rank_rep).mean(), MRR_hon=(1 / s.rank_hon).mean()))
    pd.DataFrame(rel).to_csv(os.path.join(args.out, "exp_R_kg_relations.csv"), index=False)

    # ---- certificates on the pooled AUC (pairwise-linear kernel, common rho)
    rho = pv[models[0]]["rho"]
    w = 1 - rho
    M = {m: pv[m]["AUC_rep"] for m in models}
    H = {m: pv[m]["AUC_hon"] for m in models}
    R = {m: pv[m]["AUC_det"] for m in models}
    dis = pd.read_csv(os.path.join(args.out, "exp_R_kg_disagree.csv"))
    Dm = {(r.i, r.j): r.D for r in dis.itertuples()}
    idx = {m: k for k, m in enumerate(models)}
    cert = []

    def record(name, cmax):
        for a, b in itertools.combinations(models, 2):
            d = M[a] - M[b]
            ok = (d > (1 - w) * cmax[idx[a], idx[b]]) or (-d > (1 - w) * cmax[idx[b], idx[a]])
            hon_order = np.sign(H[a] - H[b])
            cert.append(dict(disclosure=name, i=a, j=b, d_rep=d, certified=bool(ok),
                             certified_and_wrong=bool(ok and np.sign(d) != hon_order and hon_order != 0)))

    nm = len(models)
    box = certify.diff_constraint_max(np.zeros(nm), np.ones(nm), None)
    record("published scores (box)", box)
    C = np.full((nm, nm), np.inf)
    for (a, b), v in Dm.items():
        C[idx[a], idx[b]] = C[idx[b], idx[a]] = v
    record("pairwise disagreement", certify.diff_constraint_max(np.zeros(nm), np.ones(nm), C))
    for K in (2, 4, 8, 16):
        lo = np.array([math.floor(R[m] * K) / K for m in models])
        hi = np.minimum(lo + 1.0 / K, 1.0)
        record(f"K={K} levels", certify.diff_constraint_max(lo, hi, None))
        record(f"K={K} levels + pairwise", certify.diff_constraint_max(lo, hi, C))
    cert = pd.DataFrame(cert)
    cert["rho"] = rho
    cert.to_csv(os.path.join(args.out, "exp_R_kg_certificates.csv"), index=False)
    print(f"pooled rho = {rho:.4f}")
    print(cert.groupby("disclosure", sort=False).agg(certified=("certified", "sum"),
                                                     wrong=("certified_and_wrong", "sum")).to_string())
    bounds_stage(args, q)


def bounds_stage(args, q=None):
    """Published MRR / Hits@k: what they identify about the honest values and the order.

    The reader knows, per test query, the counts n_f and n_i after filtering (they follow from
    the dataset and WordNet, not from predictions), not the ranks. Honest >= reported always.
    Hits@k: certify.hits_interval gives the exact identified set. MRR: certify.mrr_witness
    builds a rank vector with (almost exactly) the model's reported MRR in which every query
    with n_i >= 1 is honestly ranked first; its honest MRR is a lower bound on the upper end of
    the identified set. A pair's reported order is shown *not* identified if one model's
    witness beats the other's actual honest value (the actual ranks are a consistent
    configuration, and under (A3) models are unrelated)."""
    if q is None:
        q = add_ranks(pd.read_csv(os.path.join(args.out, "exp_R_kg_queries.csv.gz")))
    models = [m for m in MODELS if m in set(q.model)]
    base = q[q.model == models[0]].sort_values(["triple", "direction"])
    n_f, n_i = base.n_f.to_numpy(), base.n_i.to_numpy()
    for m in models[1:]:  # counts are model-independent
        s = q[q.model == m].sort_values(["triple", "direction"])
        assert np.array_equal(s.n_i.to_numpy(), n_i) and np.array_equal(s.n_f.to_numpy(), n_f)
    Q = len(n_i)
    rows = []
    for metric in ("MRR", "H1", "H3", "H10"):
        for m in models:
            s = q[q.model == m].sort_values(["triple", "direction"])
            if metric == "MRR":
                rep, hon = (1.0 / s.rank_rep).mean(), (1.0 / s.rank_hon).mean()
                wit = certify.mrr_witness(n_f, n_i, rep)
                upper, wit_rep, exact = (wit[3], wit[2], False) if wit else (np.nan, np.nan, False)
                lower = rep
            else:
                k = int(metric[1:])
                hits = int((s.rank_rep <= k).sum())
                rep, hon = hits / Q, (s.rank_hon <= k).mean()
                lo, hi = certify.hits_interval(n_f, n_i, hits, k)
                lower, upper, wit_rep, exact = lo / Q, hi / Q, rep, True
            rows.append(dict(metric=metric, model=m, reported=rep, honest=hon, lower=lower,
                             upper=upper, upper_is_exact=exact, witness_reported=wit_rep,
                             honest_inside=bool(lower - 1e-12 <= hon <= upper + 1e-12)))
    b = pd.DataFrame(rows)
    b["witness_shortfall"] = b.reported - b.witness_reported
    b["share_queries_no_infeasible"] = float((n_i == 0).mean())
    pair_rows = []
    for metric, g in b.groupby("metric", sort=False):
        g = g.set_index("model")
        for x, y in itertools.combinations(models, 2):
            hi_m, lo_m = (x, y) if g.reported[x] >= g.reported[y] else (y, x)
            # reported order hi_m above lo_m is not identified if lo_m can honestly beat hi_m
            not_identified = g.upper[lo_m] > g.honest[hi_m]
            pair_rows.append(dict(metric=metric, above=hi_m, below=lo_m,
                                  order_shown_not_identified=bool(not_identified)))
    pr = pd.DataFrame(pair_rows)
    b.to_csv(os.path.join(args.out, "exp_R_kg_rankmetric_bounds.csv"), index=False)
    pr.to_csv(os.path.join(args.out, "exp_R_kg_rankmetric_pairs.csv"), index=False)
    print(f"queries with no infeasible candidate: {(n_i == 0).mean():.4f} of {Q}")
    print(b.round(5).to_string())
    print(pr.groupby("metric", sort=False).order_shown_not_identified.agg(["sum", "size"]).to_string())


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--data", required=True, help="folder with raw/, wnrr/ and wndb/")
    ap.add_argument("--out", default=os.path.join(HERE, "..", "results", "kg"))
    ap.add_argument("--stage", choices=["score", "analyse", "bounds", "all"], default="all")
    ap.add_argument("--models", nargs="+", default=MODELS)
    ap.add_argument("--batch", type=int, default=128)
    ap.add_argument("--boot", type=int, default=2000)
    args = ap.parse_args()
    torch.set_num_threads(min(8, os.cpu_count() or 1))
    if args.stage in ("score", "all"):
        score_stage(args)
    if args.stage in ("analyse", "all"):
        analyse_stage(args)
    if args.stage == "bounds":
        bounds_stage(args)


if __name__ == "__main__":
    main()
