# Thin wrapper around build.py (which does the work and runs on machines without make).
PYTHON ?= python
RESULTS ?= results

.PHONY: paper audit archive all test

paper:
	$(PYTHON) -I build.py paper --results $(RESULTS)

audit:
	$(PYTHON) -I build.py audit --results $(RESULTS)

archive:
	$(PYTHON) -I build.py archive

all:
	$(PYTHON) -I build.py all --results $(RESULTS)

test:
	$(PYTHON) -I -m pytest -q code
