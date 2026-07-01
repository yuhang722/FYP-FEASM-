from __future__ import annotations

import argparse
import random
import shutil
from pathlib import Path


IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def copy_split(
    source_root: str | Path,
    output_root: str | Path,
    val_ratio: float = 0.1,
    seed: int = 42,
) -> None:
    source_root = Path(source_root)
    output_root = Path(output_root)

    if not source_root.exists():
        raise FileNotFoundError(f"Source folder does not exist: {source_root}")
    if not 0 < val_ratio < 1:
        raise ValueError("val_ratio must be between 0 and 1")

    rng = random.Random(seed)
    train_out = output_root / "train"
    val_out = output_root / "val"
    train_out.mkdir(parents=True, exist_ok=True)
    val_out.mkdir(parents=True, exist_ok=True)

    class_dirs = sorted(path for path in source_root.iterdir() if path.is_dir())
    if not class_dirs:
        raise ValueError(f"No class directories found under {source_root}")

    for class_dir in class_dirs:
        files = sorted(
            path for path in class_dir.iterdir()
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        )
        if len(files) < 2:
            raise ValueError(
                f"Class {class_dir.name!r} needs at least 2 images to create train/val split"
            )

        rng.shuffle(files)
        val_count = max(1, int(len(files) * val_ratio))
        val_files = set(files[:val_count])

        for split_root in (train_out / class_dir.name, val_out / class_dir.name):
            split_root.mkdir(parents=True, exist_ok=True)

        for file_path in files:
            destination_root = val_out if file_path in val_files else train_out
            shutil.copy2(file_path, destination_root / class_dir.name / file_path.name)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Create train/val splits from an ImageFolder train directory.")
    parser.add_argument("--source-train-dir", type=Path, required=True, help="Original training folder containing class subfolders")
    parser.add_argument("--output-dir", type=Path, required=True, help="Output folder where train/val splits will be written")
    parser.add_argument("--val-ratio", type=float, default=0.1, help="Fraction of each class copied into val")
    parser.add_argument("--seed", type=int, default=42, help="Random seed for reproducible splits")
    return parser


def main() -> None:
    args = build_arg_parser().parse_args()
    copy_split(
        source_root=args.source_train_dir,
        output_root=args.output_dir,
        val_ratio=args.val_ratio,
        seed=args.seed,
    )


if __name__ == "__main__":
    main()
