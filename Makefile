.PHONY: setup synth train up down logs seed demo test clean

VENV := .venv
PY := $(VENV)/bin/python
PIP := $(VENV)/bin/pip

setup:
	python3 -m venv $(VENV)
	$(PIP) install --upgrade pip -q
	$(PIP) install -e shared/contracts -q
	$(PIP) install -q numpy pandas scikit-learn lightgbm shap joblib pyyaml httpx

synth: setup
	$(PY) ml/synth/generate.py

train: synth
	$(PY) ml/train.py

up:
	docker compose up --build -d

down:
	docker compose down

logs:
	docker compose logs -f

seed: setup
	$(PY) scripts/seed.py

demo: setup
	$(PY) scripts/demo.py

test: setup
	$(PIP) install -q pytest sqlalchemy fastapi
	PYTHONPATH=services/sandbox-aa $(PY) -m pytest services/sandbox-aa/tests -v

clean:
	docker compose down -v
	rm -rf ml/artifacts/*.csv ml/artifacts/*.joblib ml/artifacts/*.json
