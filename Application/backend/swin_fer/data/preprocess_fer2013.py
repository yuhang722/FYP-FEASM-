from __future__ import annotations

import argparse
from pathlib import Path
from typing import Mapping

import numpy as np
import pandas as pd
from PIL import Image
from tqdm import tqdm


DEFAULT_EMOTION_LABELS: dict[int, str] = {
    0: "Angry",
    1: "Disgust",
    2: "Fear",
    3: "Happy",
    4: "Sad",
    5: "Surprise",
    6: "Neutral",
}

USAGE_TO_SPLIT = {
    "Training": "train",
    "PublicTest": "val",
    "PrivateTest": "test",
}


def preprocess_fer2013(
    input_csv: str | Path,
    output_dir: str | Path,
    emotion_labels: Mapping[int, str] | None = None,
    image_size: int = 48,
    image_suffix: str = ".jpg",
) -> None:
    input_csv = Path(input_csv)
    output_dir = Path(output_dir)
    labels = dict(emotion_labels or DEFAULT_EMOTION_LABELS)

    output_dir.mkdir(parents=True, exist_ok=True)
    for split in USAGE_TO_SPLIT.values():
        for label_name in labels.values():
            (output_dir / split / label_name).mkdir(parents=True, exist_ok=True)

    dataframe = pd.read_csv(input_csv)
    required_columns = {"emotion", "pixels", "Usage"}
    missing_columns = required_columns - set(dataframe.columns)
    if missing_columns:
        raise ValueError(f"FER2013 CSV is missing columns: {sorted(missing_columns)}")

    for index, row in tqdm(
        dataframe.iterrows(),
        total=dataframe.shape[0],
        desc="Processing FER2013",
    ):
        emotion_id = int(row["emotion"])
        if emotion_id not in labels:
            raise ValueError(f"Unknown emotion id {emotion_id} at row {index}")

        usage = str(row["Usage"])
        split_name = USAGE_TO_SPLIT.get(usage)
        if split_name is None:
            raise ValueError(f"Unknown Usage value {usage!r} at row {index}")

        pixels = np.fromstring(str(row["pixels"]), dtype=np.uint8, sep=" ")
        expected_pixels = image_size * image_size
        if pixels.size != expected_pixels:
            raise ValueError(
                f"Row {index} has {pixels.size} pixels; expected {expected_pixels}"
            )

        image = Image.fromarray(pixels.reshape(image_size, image_size), mode="L")
        image_path = output_dir / split_name / labels[emotion_id] / f"{index}{image_suffix}"
        image.save(image_path)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Convert FER2013 CSV into ImageFolder layout.")
    parser.add_argument("--input-csv", type=Path, required=True, help="Path to fer2013.csv")
    parser.add_argument(
        "--output-dir",
        type=Path,
        required=True,
        help="Destination directory containing train/val/test folders",
    )
    parser.add_argument(
        "--image-size",
        type=int,
        default=48,
        help="FER2013 image size before conversion",
    )
    parser.add_argument(
        "--image-suffix",
        default=".jpg",
        help="Output file suffix, e.g. .jpg or .png",
    )
    return parser


def main() -> None:
    parser = build_arg_parser()
    args = parser.parse_args()
    preprocess_fer2013(
        input_csv=args.input_csv,
        output_dir=args.output_dir,
        image_size=args.image_size,
        image_suffix=args.image_suffix,
    )


if __name__ == "__main__":
    main()
