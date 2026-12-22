# PLAN: strengthen "Scored on Outcomes That Cannot Occur" for ICML 2027

Target: a paper that could earn about 7/10. This cannot be guaranteed. The current estimate is 3/10.

## Rules for Claude Code (copy into CLAUDE.md)

1. Every number in the paper comes from a script and a logged result file. Never type a number by hand.
2. Never invent or recall a citation. Verify each against its source.
3. Before each experiment, write the hypothesis and pass/fail rule to `protocol/` and commit it.
4. Report failed hypotheses. Do not tune a rule, filter or benchmark until it gives the wanted answer.
5. Do not edit existing result files. New runs go in new files.
6. Every theorem gets a proof and a brute-force test on small instances. Passing tests do not replace a human check of the proof.
7. At each GATE, stop and report to the authors. Do not continue on your own.

## Phase 0: Clean and reproduce

- Map the repo. Run the rerun-everything script and list every number that differs from the PDF.
- Remove all "Revision 3" text and the `review/...` path. Scan the PDF and code archive for drafting notes and identifying details.
- Replace "52x" with the pooled ratio (about 3.9x over Table 2 without Prophet Arena), computed by script. Name the board if quoting 52x.
- Remove the falsified vaccination board from all totals.
- Fix the duplicate Reich 2019a/b entry.
- Reconcile Figure 2C's 1,826 certified pairs with the table totals.
- Label 2026-27 FluSight as a partial season.

**Done when:** `make paper` builds, and `audit_numbers.py` matches every number in the text to a result file.

## Phase 1: Informative bounds for rank metrics

Problem: the MRR bound is nearly vacuous because every determined candidate may sit above the answer.

Hypothesis to test (not yet proven): a sensitivity bound gives informative results. Let r be the reported rank and j the number of determined candidates above the answer. Assume j <= kappa (r - 1).

- kappa = 0 returns the published scores. kappa = 1 is the current worst case.
- Derive sharp MRR and Hits@k intervals for a given kappa.
- For each model pair, compute the breakdown value kappa*: the largest kappa at which the order is still certified.
- Handle both the per-query and the average-over-queries versions. Expect the per-query one to fail for TransE.
- Measure the true kappa from predictions and compare it with kappa*.
- Check prior work on breakdown analysis and type-constrained evaluation first.

**GATE 1:** continue only if the bounds are sharp, the proofs hold, and kappa* certifies a meaningful number of WN18RR pairs at a kappa that can be justified without predictions. Otherwise drop this and keep rank metrics as a limitation.

## Phase 2: A benchmark that matters

- Screen candidates in one table before running models: schema-typed biomedical knowledge graphs (for example Hetionet) and any widely used leaderboard with a logical or schema-based rule.
- For each, record: rule, category, rho, how the official evaluator treats impossible candidates, recent checkpoints available, compute needed.
- Discard any whose evaluator already filters them.
- Pre-register, then run the best one or two with recent released models.

**GATE 2:** include a benchmark only if rho is material, the rule is exact, and the models are current. A null result is reported, not replaced by searching until something flips.

## Phase 3: Answer "why not just publish H?"

- Main argument: the certificates apply to existing tables when predictions are unavailable or models cannot be rerun.
- Look for real leaderboards of that kind and document them.
- Add the obvious baseline (publish H) to the disclosure comparison and say plainly that it is better when possible.
- If no setting needs K-level disclosure, move Theorem 4.1 to the appendix.

## Phase 4: Rewrite

Main body order:
1. One worked example.
2. Identification (pairs, rankings, reversals).
3. The Phase 1 result, if it passed.
4. Evidence: forecasting reversals (state that seven weak models account for almost all), then link prediction.
5. What benchmarks should do.

- Say "cannot be certified", not "establishes nothing".
- Present "no certificate failed" as a sanity check, since the theorem implies it.
- Move ICLR, vaccination and lineages to the appendix.
- Freeze the title and abstract once the gate results are in.

## Phase 5: Attack and submit

- Run three fresh sessions as hostile reviewers (theory, empirical, skeptic). Give them only the PDF.
- Log each objection as fixed, rebutted or accepted limitation.
- Get at least one human researcher outside the project to review before submitting. Model reviews are not evidence of a score.
- Check anonymity, page limit, AI disclosure, fee or waiver, and a clean-machine rerun.
- Submit.

## Decision point (after Gates 1 and 2)

| Gates passed | Plan |
|---|---|
| Both | Submit to ICML with the new results in the lead |
| One | Submit, expecting a borderline outcome |
| Neither | Decide between a clean submission and a benchmarks-focused venue |

## First prompt for Claude Code

> Read PLAN.md and the paper. Do Phase 0 only. First list the repo layout and what you will change, then wait for my approval.
