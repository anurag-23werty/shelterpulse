.PHONY: test build deploy local-deploy backfill sim

test:
	pytest -q

build:
	sam build --use-container

deploy:
	sam deploy

local-deploy:
	samlocal build --use-container && samlocal deploy --config-env local

backfill:
	python scripts/backfill_dusib.py

sim:
	python sim/compare.py --nights 50 --teams 4 --out sim/results.json
