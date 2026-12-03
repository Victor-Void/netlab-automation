.PHONY: demo verify test lint

demo:            ## verify the S1 lab from recorded output — no lab, no network
	python3 -m labkit.check --lab s1 --replay --report reports/s1-verify.md

test:
	python3 -m pytest

lint:
	ruff check .

verify: lint test demo
