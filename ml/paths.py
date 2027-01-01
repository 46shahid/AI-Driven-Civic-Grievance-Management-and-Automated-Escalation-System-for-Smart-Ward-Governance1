"""Files named on the command line must be inside the project folder, so a mistyped path cannot overwrite something else."""
import os
from pathlib import Path

ROOT = os.path.realpath(Path(__file__).parents[1])


def project_path(name: str | Path) -> Path:
    path = os.path.realpath(name)
    if not path.startswith(ROOT + os.sep):
        raise SystemExit(f"{name} is outside the project folder {ROOT}")
    return Path(path)
