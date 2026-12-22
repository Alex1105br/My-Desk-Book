PYTHON ?= $(if $(and $(VIRTUAL_ENV),$(wildcard $(VIRTUAL_ENV)/bin/python)),$(VIRTUAL_ENV)/bin/python,$(if $(wildcard .venv/bin/python),.venv/bin/python,python3))

.PHONY: create-db run test

create-db:
	$(PYTHON) scripts/create_database.py

run: create-db
	$(PYTHON) -m flask --app app run --debug

test:
	$(PYTHON) -m pytest --verbose --tb=short