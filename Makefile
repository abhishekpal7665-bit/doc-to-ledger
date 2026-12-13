.PHONY: install test lint dataset bench-rules bench-local report serve

install:
	pip install -e ".[dev]"

test:
	pytest -q

lint:
	ruff check .

dataset:
	python -m doc_to_ledger.bench.generate --out data/synthetic --n 60 --seed 7

bench-rules: dataset
	python -m doc_to_ledger.bench.run --data data/synthetic --extractor rules --name rules-baseline

# Requires: ollama serve  &&  ollama pull qwen2.5:14b
bench-local: dataset
	python -m doc_to_ledger.bench.run --data data/synthetic --extractor ollama --model qwen2.5:14b --name qwen2.5-14b

report:
	python -m doc_to_ledger.bench.report

serve:
	d2l serve --port 8000
