PYTHON ?= .venv/bin/python

.PHONY: install validate smoke radio film clean-cache

install:
	$(PYTHON) -m pip install -r requirements.txt

validate:
	$(PYTHON) run.py --validate

smoke:
	$(PYTHON) run.py --smoke

radio:
	$(PYTHON) run.py --mode radio

film:
	$(PYTHON) run.py --mode final

clean-cache:
	rm -rf outputs/.cache/*
