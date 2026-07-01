from __future__ import annotations

from pathlib import Path
import sys

if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parents[1]))

from app.services.stress_analyzer import (
    DEFAULT_PRETRAINED_CHECKPOINT_PATH,
    PRETRAINED_CHECKPOINT_ENV_VAR,
    select_best_checkpoint_path,
)


def main() -> None:
    print(f"default_pretrained_path: {DEFAULT_PRETRAINED_CHECKPOINT_PATH}")
    print(f"env_var: {PRETRAINED_CHECKPOINT_ENV_VAR}")
    print(f"selected_checkpoint: {select_best_checkpoint_path()}")


if __name__ == "__main__":
    main()
