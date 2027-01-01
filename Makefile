.PHONY: setup init build run start test lint api web worker browser
export PYTHONPATH := apps/api
JARVIS_PORT ?= 18743
export JARVIS_PORT
setup:
	uv sync --frozen --extra gemini
	npm --prefix apps/web ci --no-fund --no-audit
init:
	uv run --frozen python -m jarvis.setup
build:
	npm --prefix apps/web run build
run: build
	$(MAKE) start
start:
	uv run --frozen --extra gemini python -m jarvis.local
test:
	uv run --frozen --extra gemini pytest -q
lint:
	uv run --frozen ruff check apps/api tests scripts
	uv run --frozen ruff format --check apps/api tests scripts
	uv run --frozen mypy apps/api
	npm --prefix apps/web run lint
api:
	umask 077 && uv run --frozen uvicorn jarvis.api:app --host 127.0.0.1 --port $(JARVIS_PORT) --no-access-log
web:
	npm --prefix apps/web run dev
worker:
	umask 077 && uv run --frozen python -m jarvis.worker
browser: build
	uv sync --frozen --extra gemini --extra voice
	npm --prefix apps/web test

.PHONY: test-gemini
test-gemini:
	uv run --frozen --extra gemini pytest -q tests/test_gemini_probe.py

.PHONY: compose-check
compose-check:
	uv run --frozen python scripts/compose_check.py

.PHONY: test-voice
test-voice:
	uv run --frozen --extra telegram --extra voice --extra gemini --group voice-test pytest -q tests/test_voice.py tests/optional/voice_smoke.py

.PHONY: configure-telegram configure-gemini
configure-telegram:
	uv run --frozen --extra telegram python -m jarvis.configure telegram
configure-gemini:
	uv run --frozen python -m jarvis.configure gemini

.PHONY: pair-device device device-fingerprint
pair-device:
	uv run --frozen python -m jarvis.device_client pair
device:
	uv run --frozen python -m jarvis.device_client run
device-fingerprint:
	uv run --frozen python -m jarvis.device_client fingerprint

.PHONY: backup restore
backup:
	uv run --frozen python -m jarvis.recovery backup
restore:
	uv run --frozen python -m jarvis.recovery restore

.PHONY: run-voice
run-voice: build
	JARVIS_LOCAL_VOICE=1 uv run --frozen --extra voice --extra telegram --extra gemini python -m jarvis.local

.PHONY: desktop desktop-build
desktop:
	.venv/bin/python -m jarvis.desktop
.PHONY: install-desktop
install-desktop: desktop-build
	uv run --frozen python -m jarvis.desktop install
desktop-build: build
	npm --prefix apps/web run desktop:build

.PHONY: agent-demo
agent-demo:
	uv run --frozen --extra gemini python scripts/agent_demo.py
