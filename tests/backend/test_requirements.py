"""The checks install .github/requirements.lock.txt: this fails when it no longer matches the requirements files."""
from importlib.metadata import version
from pathlib import Path

import pytest
from packaging.requirements import Requirement

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("line", [line for name in ("backend/requirements.txt", "requirements-ml.txt")
                                  for line in (ROOT / name).read_text().splitlines() if line and not line.startswith("#")])
def test_installed_version_is_the_one_asked_for(line):
    wanted = Requirement(line)
    assert wanted.specifier.contains(version(wanted.name))
