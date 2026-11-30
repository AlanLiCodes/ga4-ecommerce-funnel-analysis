PY ?= python
GCP_PROJECT ?=

.PHONY: help install auth dry-run extract build all test clean

help:
	@echo "make install                      install Python dependencies"
	@echo "make auth                         log in to Google Cloud (one time)"
	@echo "make dry-run GCP_PROJECT=<id>     estimate GB scanned per query"
	@echo "make extract GCP_PROJECT=<id>     run sql/ on BigQuery -> data/processed/*.csv"
	@echo "make build                        figures, findings, PM memo, README block, dashboard"
	@echo "make all GCP_PROJECT=<id>         extract + build"
	@echo "make test                         run tests (no GCP needed)"

install:
	$(PY) -m pip install -r requirements.txt

auth:
	gcloud auth application-default login

dry-run:
	$(PY) -m src.extract --project $(GCP_PROJECT) --dry-run

extract:
	$(PY) -m src.extract --project $(GCP_PROJECT)

build:
	$(PY) -m src.build

all: extract build

test:
	$(PY) -m pytest -q

clean:
	rm -rf reports/figures/*.png reports/findings.md reports/pm_memo.md docs/index.html
