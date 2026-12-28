lint:
	ruff check .
	ruff format --check .
	sqlfluff lint dbt/models

test:
	python -m pytest -q -p no:cacheprovider tests/

data-test:
	cd dbt && DBT_PROFILES_DIR=. dbt build --no-use-colors --quiet

ci: lint test data-test
	@echo "CI PASSED"

fmt:
	ruff check --fix --quiet .
	ruff format --quiet .
	sqlfluff fix --quiet dbt/models
