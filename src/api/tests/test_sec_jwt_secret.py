"""B7: the API refuses to start without a strong JWT secret."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def _import_app(secret):
    env = {k: v for k, v in os.environ.items() if k != "JWT_SECRET_KEY"}
    if secret is not None:
        env["JWT_SECRET_KEY"] = secret
    return subprocess.run([sys.executable, "-c", "import src.api.main"],
                          cwd=ROOT, env=env, capture_output=True, text=True)


@pytest.mark.parametrize("secret", [None, "", "too-short"])
def test_app_refuses_weak_or_missing_secret(secret):
    r = _import_app(secret)
    assert r.returncode != 0
    assert "JWT_SECRET_KEY must be set" in r.stderr


def test_app_starts_with_strong_secret():
    r = _import_app("a" * 32)
    assert r.returncode == 0, r.stderr
