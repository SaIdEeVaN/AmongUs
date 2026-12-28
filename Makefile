# Among Us Live Event: developer shortcuts.
# Windows organizers: every target is a plain command, run them directly.

PY ?= .venv/bin/python

.PHONY: setup pack pack-java pack-cpp pack-c verify test ui run demo demo-lite demo-fast sandbox-image clean

setup:            ## create venv, install server + dev deps, install UI deps
	python3 -m venv .venv
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install -e ".[dev]"
	cd portal && npm ci

pack:             ## regenerate the sample content pack (releases, patches, hidden tests)
	$(PY) -m challenge.build

pack-java:        ## regenerate and prove the Java pack in pack/langs/java (needs a JDK)
	$(PY) -m challenge.build_lang java

pack-cpp:         ## regenerate and prove the C++ pack in pack/langs/cpp (needs g++, about 9 minutes)
	$(PY) -m challenge.build_lang cpp

pack-c:           ## regenerate and prove the C pack in pack/langs/c (needs gcc, about 2 minutes)
	$(PY) -m challenge.build_lang c

verify:           ## prove every patch applies to a clean release and 10 edited copies
	$(PY) -m challenge.verify --pack pack

test:             ## unit tests: rules, API, tooling
	$(PY) -m pytest

ui:               ## build the React portal into portal/dist (committed for offline laptops)
	cd portal && npm run build

run:              ## start the game server on 0.0.0.0:8000
	$(PY) -m amongus serve

demo:             ## bot teams through the REAL pipeline (git patches, pytest sandbox), everything on one machine
	$(PY) -m amongus demo

demo-lite:        ## 60 bot teams in-process, REAL TIME (a round is 30 minutes), no code runs, loops forever
	$(PY) -m amongus demo --lite --teams 60 --loop

demo-fast:        ## the same, 20x speed (a round in 90 seconds) for a quick tour of every screen
	$(PY) -m amongus demo --lite --teams 60 --scale 20 --loop

sandbox-image:    ## build the scoring sandbox image, once, for AMONGUS_RUNNER=docker
	docker build -f deploy/sandbox.Dockerfile -t amongus-sandbox .

clean:            ## scratch only: event data in data/ is never touched
	rm -rf pack/_work challenge/_work .pytest_cache
