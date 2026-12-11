.PHONY: all uninstall clean install build check-syntax-errors format-style check-style docs docs-serve test

all: test

uninstall:
	uv pip freeze | grep -v "^-e" | xargs uv pip uninstall -y

clean:
	rm -rf build dist
	find . -name '*.pyc' -exec rm \{\} \;

install:
	@# Install OpenFisca-CEQ for development.
	@# `make install` installs the editable version of OpenFisca-CEQ.
	@# This allows contributors to test as they code.
	@# uv sync creates the virtual environment and installs the locked dependencies (uv.lock);
	@# --extra dev adds the development tools.
	@command -v uv >/dev/null 2>&1 || { echo "Error: uv is not installed. Install it with: curl -LsSf https://astral.sh/uv/install.sh | sh"; exit 1; }
	uv sync --extra dev

build: clean
	@# Install OpenFisca-CEQ for deployment and publishing.
	@# `make build` allows us to be be sure tests are run against the packaged version
	@# of OpenFisca-CEQ, the same we put in the hands of users and reusers.
	uv build
	find dist -name "*.whl" -exec uv pip install --upgrade {}[dev] \;

check-syntax-errors:
	uv run python -m compileall -q openfisca_ceq

format-style:
	@# Do not analyse .gitignored files.
	@# `make` needs `$$` to output `$`. Ref: http://stackoverflow.com/questions/2382764.
	uv run ruff format `git ls-files | grep "\.py$$"`
	uv run ruff check --fix `git ls-files | grep "\.py$$"`

check-style:
	@# Do not analyse .gitignored files.
	@# `make` needs `$$` to output `$`. Ref: http://stackoverflow.com/questions/2382764.
	uv run ruff check `git ls-files | grep "\.py$$"`
	uv run ruff format --check `git ls-files | grep "\.py$$"`

docs:
	uv run --extra docs mkdocs build --strict

docs-serve:
	uv run --extra docs mkdocs serve

test: check-syntax-errors check-style
	@# Launch tests from openfisca_ceq/tests directory (and not .) because TaxBenefitSystem must be initialized
	@# before parsing source files containing formulas.
	@# The core tests are data-free: YAML cases (openfisca_ceq/tests/formulas) and pytest modules,
	@# both collected by `openfisca test`.
	uv run openfisca test --country-package openfisca_ceq openfisca_ceq/tests
