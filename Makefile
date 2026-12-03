PY ?= python

.PHONY: install demo test evaluate bench api dashboard docker lock
install:
	$(PY) -m pip install -r requirements-dev.txt
	$(PY) -m pip install --no-deps -e .
demo:
	$(PY) -m voiceguard demo
test:
	$(PY) -m pytest --cov
evaluate:
	$(PY) -m voiceguard evaluate
bench:
	$(PY) -m voiceguard bench --sizes 100 1000 10000 100000
api:
	$(PY) -m voiceguard serve
dashboard:
	$(PY) -m streamlit run dashboard/app.py
docker:
	docker build -t voiceguard . && docker run --rm voiceguard
lock:
	uv pip compile requirements.in --universal --python-version 3.12 -o requirements.txt
	uv pip compile requirements-core.in -c requirements.txt --universal --python-version 3.12 -o requirements-core.txt
	uv pip compile requirements-dev.in -c requirements.txt --universal --python-version 3.12 -o requirements-dev.txt
