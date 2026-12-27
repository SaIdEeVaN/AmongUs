
"""Cross-platform owner-only permissions for sensitive files."""
import csv
import os
import subprocess
import sys
from pathlib import Path


def owner_only(fd, path):
    """Restrict a sensitive file to its owner.

    POSIX: mode 0600.
    Windows: disable inherited ACLs and grant access to the current user SID.
    """
    path = Path(path)

    if os.name == "nt":
        result = subprocess.run(
            ["whoami", "/user", "/fo", "csv", "/nh"],
            check=True,
            capture_output=True,
            text=True,
        )
        rows = list(csv.reader(result.stdout.splitlines()))
        if not rows or len(rows[0]) < 2:
            raise RuntimeError("Could not determine the current Windows user SID.")

        sid = rows[0][1].strip()
        if not sid.startswith("S-1-"):
            raise RuntimeError("Invalid Windows user SID.")

        subprocess.run(
            [
                "icacls",
                str(path),
                "/inheritance:r",
                "/grant:r",
                f"*{sid}:(F)",
            ],
            check=True,
            capture_output=True,
            text=True,
        )
    else:
        if fd is not None:
            os.fchmod(fd, 0o600)
        else:
            os.chmod(path, 0o600)