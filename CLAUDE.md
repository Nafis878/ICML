# Working rules for this repository

These rules come from PLAN.md and apply to every session.

1. Every number in the paper comes from a script and a logged result file. Never type a number by hand.
2. Never invent or recall a citation. Verify each against its source.
3. Before each experiment, write the hypothesis and pass/fail rule to `protocol/` and commit it.
4. Report failed hypotheses. Do not tune a rule, filter or benchmark until it gives the wanted answer.
5. Do not edit existing result files. New runs go in new files.
6. Every theorem gets a proof and a brute-force test on small instances. Passing tests do not replace a human check of the proof.
7. At each GATE, stop and report to the authors. Do not continue on your own.

## Standing constraints

- Run Python with `-I`. Python: `..\tools\python311\python.exe`; TeX: `..\tools\TinyTeX\bin\windows`; git: `..\tools\mingit\cmd\git.exe`.
- No paid APIs. API keys (e.g. `DELPHI_EPIDATA_KEY`) only through environment variables, never in files or output.
- The submission is double-blind: never link this repository or name the authors in the paper or the supplementary archive.
- Keep the Limitations section. Report negative findings as prominently as positive ones.
- Numbers not yet computed are written as `\PENDING{...}` and grepped before any build is called final.
- `audit/numbers_registry.py` maps every number in the paper to its source; `python -I code/audit_numbers.py --results results` must pass before a PDF is released (`python -I build.py all` runs it with the paper build, the archive and the release scan).
- Commits use `Nafis878 <Nafis878@users.noreply.github.com>`.
