PYTHON ?= .venv-research/bin/python
PYTHON_ABS := $(abspath $(PYTHON))
CONTROL_ROOT := $(CURDIR)
DATA_ROOT ?= $(CONTROL_ROOT)/../rufangchaoshengtxfg/BUS-UCLM
CANONICAL_ROOT ?= $(CONTROL_ROOT)/../rufangchaoshengtxfg
DEMO_RUN_DIR ?= $(CONTROL_ROOT)/research_env/runs/demo-egeunet
PAPER_TEST_DIR ?= $(CONTROL_ROOT)/projects/segmentation-paper-test

.PHONY: env-report smoke mlflow-demo manifest split dry-run train-demo export-demo latex-test compile

env-report:
	$(PYTHON) scripts/verify_environment.py

smoke:
	$(PYTHON) scripts/smoke_test_unet.py --device auto

mlflow-demo:
	MLFLOW_DISABLE_AGENT_HINT=1 $(PYTHON) scripts/mlflow_demo.py --tracking-dir research_env/mlruns --device auto

manifest:
	$(PYTHON) scripts/generate_data_manifest.py \
		--control-root "$(CONTROL_ROOT)" \
		--data-root "$(DATA_ROOT)" \
		--output research_env/manifests/canonical_inventory_2026-10-17.json

split:
	$(PYTHON) scripts/create_group_split.py \
		--data-root "$(DATA_ROOT)" \
		--output research_env/manifests/candidate_group_split_2026-10-17.json

dry-run:
	$(PYTHON) scripts/real_data_dry_run.py \
		--data-root "$(DATA_ROOT)" \
		--split-manifest research_env/manifests/candidate_group_split_2026-10-17.json \
		--device auto --samples 4

train-demo:
	mkdir -p "$(DEMO_RUN_DIR)"
	cd "$(CANONICAL_ROOT)" && MLFLOW_DISABLE_AGENT_HINT=1 "$(PYTHON_ABS)" train.py \
		--dry-run --device auto --network egeunet \
		--mlflow --mlflow-tracking-dir "$(CONTROL_ROOT)/research_env/mlruns" \
		--work-dir "$(DEMO_RUN_DIR)" --run-name control-root-demo

export-demo: train-demo
	$(PYTHON) scripts/export_run_artifacts.py \
		--run-dir "$(DEMO_RUN_DIR)" \
		--output-dir "$(PAPER_TEST_DIR)/generated"

latex-test: export-demo
	cd "$(PAPER_TEST_DIR)" && latexmk -pdf -interaction=nonstopmode -file-line-error -outdir=build main.tex

compile:
	$(PYTHON) -m py_compile scripts/*.py research_env/runtime/*.py
