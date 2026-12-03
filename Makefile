.PHONY: setup lint test eval demo serve docker clean

setup:
	pip install -e ".[dev]"

lint:
	ruff check .
	ruff format --check .

test:
	AEH_PROVIDER=mock pytest -q

# Run the 40-conversation eval suite with agent-eval-harness and write a report.
eval:
	AEH_PROVIDER=mock aeh run evals/run.yaml --out runs/eval.json --min-accuracy 0.8
	aeh report runs/eval.json --out-dir reports

# Scripted conversation through the real agent, printing replies and outcomes.
demo:
	AEH_PROVIDER=mock SUPPORT_DB_PATH=:memory: python -m support_agent.demo

serve:
	uvicorn support_agent.api:app --reload --port 8000

docker:
	docker compose up --build

clean:
	rm -rf runs reports traces data .pytest_cache .ruff_cache
