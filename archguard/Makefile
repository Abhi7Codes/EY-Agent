.PHONY: install test lint format typecheck clean run-example

# Install all dependencies (requires poetry)
install:
	poetry install

# Run all tests (no network required)
test:
	poetry run pytest tests/ -v

# Run unit tests only
test-unit:
	poetry run pytest tests/unit/ -v

# Run integration tests only
test-integration:
	poetry run pytest tests/integration/ -v

# Lint with ruff
lint:
	poetry run ruff check src/ tests/

# Format with black
format:
	poetry run black src/ tests/

# Type check with mypy
typecheck:
	poetry run mypy src/archguard/

# Run all quality checks
check: lint typecheck test

# Run the CLI against the vulnerable fixture
run-example:
	poetry run python -m archguard.cli tests/fixtures/sample_vulnerable.drawio

# Run against the secure fixture
run-secure:
	poetry run python -m archguard.cli tests/fixtures/sample_secure.drawio

# Clean Python cache files
clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.pyc" -delete
	find . -name ".mypy_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -name ".pytest_cache" -exec rm -rf {} + 2>/dev/null || true
	find . -name "*.egg-info" -exec rm -rf {} + 2>/dev/null || true
