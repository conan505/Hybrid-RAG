# ===========================================
# HybridRAG Makefile
# ===========================================

.PHONY: help install install-dev run test lint format clean docker-build docker-run

# Default target
help:
	@echo "HybridRAG - Development Commands"
	@echo ""
	@echo "Usage: make [target]"
	@echo ""
	@echo "Setup:"
	@echo "  install       Install production dependencies"
	@echo "  install-dev   Install development dependencies"
	@echo "  setup         Full setup (install-dev + pre-commit)"
	@echo ""
	@echo "Development:"
	@echo "  run           Run the development server"
	@echo "  test          Run tests"
	@echo "  test-cov      Run tests with coverage"
	@echo "  lint          Run linter (ruff)"
	@echo "  format        Format code (ruff)"
	@echo "  typecheck     Run type checker (mypy)"
	@echo ""
	@echo "Docker:"
	@echo "  docker-build  Build Docker image"
	@echo "  docker-run    Run Docker container"
	@echo ""
	@echo "Utilities:"
	@echo "  clean         Remove cache and build artifacts"
	@echo "  migrate       Run database migrations"

# -------------------------------------------
# Setup
# -------------------------------------------

install:
	pip install -e .

install-dev:
	pip install -e ".[dev]"

setup: install-dev
	pre-commit install

# -------------------------------------------
# Development
# -------------------------------------------

run:
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8080

run-prod:
	uvicorn app.main:app --host 0.0.0.0 --port 8080 --workers 4

test:
	pytest tests/ -v

test-cov:
	pytest tests/ -v --cov=app --cov-report=html --cov-report=term-missing

lint:
	ruff check app/ tests/

format:
	ruff check app/ tests/ --fix
	ruff format app/ tests/

typecheck:
	mypy app/

# -------------------------------------------
# Docker
# -------------------------------------------

docker-build:
	docker build -t hybridrag:latest .

docker-run:
	docker run -p 8080:8080 --env-file .env hybridrag:latest

# -------------------------------------------
# Database
# -------------------------------------------

migrate:
	alembic upgrade head

migrate-create:
	@read -p "Migration name: " name; \
	alembic revision --autogenerate -m "$$name"

# -------------------------------------------
# Utilities
# -------------------------------------------

clean:
	rm -rf __pycache__ .pytest_cache .ruff_cache .mypy_cache
	rm -rf htmlcov .coverage
	rm -rf dist build *.egg-info
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete 2>/dev/null || true

