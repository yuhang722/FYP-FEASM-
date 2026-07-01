from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys


if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parents[2]))
    from facial_analysis.integration.facial_analysis_pipeline import FacialAnalysisPipeline
else:
    from .facial_analysis_pipeline import FacialAnalysisPipeline


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run combined Swin-FER + OpenGraphAU facial analysis on one image.")
    parser.add_argument("--image", type=Path, required=True, help="Path to the input image")
    parser.add_argument("--swin_ckpt", type=Path, required=True, help="Path to the pretrained Swin-FER checkpoint")
    parser.add_argument("--au_ckpt", type=Path, required=True, help="Path to the pretrained OpenGraphAU checkpoint")
    parser.add_argument("--au_backbone", default="swin_transformer_tiny", help="OpenGraphAU backbone name")
    parser.add_argument("--au_stage", type=int, default=1, choices=(1, 2), help="OpenGraphAU stage checkpoint to load")
    parser.add_argument("--au_threshold", type=float, default=0.5, help="Binary AU threshold applied to OpenGraphAU outputs")
    parser.add_argument("--device", default=None, help="Torch device override, for example 'cpu' or 'cuda'")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    pipeline = FacialAnalysisPipeline(
        swin_checkpoint_path=args.swin_ckpt,
        au_checkpoint_path=args.au_ckpt,
        au_backbone=args.au_backbone,
        au_stage=args.au_stage,
        device=args.device,
        au_threshold=args.au_threshold,
    )
    result = pipeline.analyze(args.image)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
