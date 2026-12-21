PYTHON ?= python3

.PHONY: create-db

create-db:
	$(PYTHON) scripts/create_database.py