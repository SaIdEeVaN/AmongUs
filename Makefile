# Among Us Live Event: developer shortcuts.
# Windows organizers: every target is a plain command, run them directly.

PY ?= .venv/bin/python

.PHONY: setup pack verify test ui run demo clean

setup:            ## create venv, install server + dev deps, install UI deps
	python3 -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -e ".[dev]"
	cd portal && npm ci

pack:             ## regenerate the sample content pack (releases, patches, hidden tests)
	$(PY) -m challenge.build

verify:           ## prove every patch applies to a clean release and 10 edited copies
	$(PY) -m challenge.verify

test:             ## unit tests: rules, API, tooling
	$(PY) -m pytest

ui:               ## build the React portal into portal/dist (committed for offline laptops)
	cd portal && npm run build

run:              ## start the game server on 0.0.0.0:8000
	$(PY) -m amongus serve

demo:             ## 60 bot teams, 10x time scale, everything on one machine
	$(PY) -m amongus demo

clean:
	rm -rf data pack/_work challenge/_work .pytest_cache
