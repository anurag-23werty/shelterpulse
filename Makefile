.PHONY: test build deploy local-deploy pipeline data train sim

test:
	pytest -q

build:
	sam build     # needs Python 3.12 on PATH; without it: sam build --use-container (Docker)

deploy:
	sam deploy

local-deploy:
	samlocal build --use-container && samlocal deploy --config-env local

# fetch -> validate -> check -> publish data/*.csv; nothing is published if a check fails
pipeline:
	python -m pipeline run

data:
	python ml/build_dataset.py

# trains, then puts each output where it is used: Lambda bundle, write-up numbers, simulator input
train: data
	python ml/train.py
	cp model/model.json src/shelterpulse/model.json
	cp model/metrics.json ml/metrics.json
	cp model/holdout.csv data/holdout.csv

sim:
	python sim/compare.py --out sim/results.json
	cp sim/results.json src/handlers/sim_results.json
