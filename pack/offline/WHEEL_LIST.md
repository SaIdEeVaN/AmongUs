# Offline Python wheel list

Prepare this wheelhouse on an internet-connected machine using the same OS, architecture and Python 3.12 version as the event laptops.

Packages: `fastapi`, `uvicorn`, `websockets`, `pytest`, `pytest-timeout`, `pyflakes`, `httpx`, `setuptools`, and `wheel`, plus their transitive dependencies.

PowerShell: `py -3.12 -m pip download -r pack/offline/requirements.txt -d wheels`

Install offline: `py -3.12 -m pip install --no-index --find-links wheels -r pack/offline/requirements.txt`

This file is the package checklist; the wheel binaries must be downloaded for the target laptop platform before the venue is disconnected.
