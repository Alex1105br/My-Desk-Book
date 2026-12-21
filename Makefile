PYTHON ?= python3

.PHONY: create-db run test

create-db:
	$(PYTHON) scripts/create_database.py

run: create-db
	$(PYTHON) -m flask --app app run --debug

test:
	$(PYTHON) -m pytest --verbose --tb=short