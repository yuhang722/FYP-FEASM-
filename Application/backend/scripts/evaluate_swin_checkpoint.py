from __future__ import annotations

import argparse
from pathlib import Path
import sys

import torch
from torch.utils.data import DataLoader
from torchvision import datasets, transforms


if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parents[1]))
    from swin_fer.models.swin_fer import CustomSwinTransformer
else:
    from ..swin_fer.models.swin_fer import CustomSwinTransformer


def build_transform() -> transforms.Compose:
    return transforms.Compose(
        [
            transforms.Grayscale(num_output_channels=3),
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225],
            ),
        ]
    )


def evaluate_checkpoint(
    checkpoint_path: Path,
    data_dir: Path,
    batch_size: int,
    num_workers: int,
    device: torch.device,
) -> tuple[float, int, int, dict[str, int]]:
    dataset = datasets.ImageFolder(root=str(data_dir), transform=build_transform())
    loader = DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=False,
        num_workers=num_workers,
        pin_memory=device.type == "cuda",
    )

    model = CustomSwinTransformer(
        num_classes=len(dataset.classes),
        pretrained=False,
        checkpoint_path=checkpoint_path,
    ).to(device)
    model.eval()

    correct = 0
    total = 0
    with torch.inference_mode():
        for images, labels in loader:
            images = images.to(device, non_blocking=True)
            labels = labels.to(device, non_blocking=True)
            logits = model(images)
            predictions = logits.argmax(dim=1)
            correct += (predictions == labels).sum().item()
            total += labels.size(0)

    accuracy = correct / total if total else 0.0
    return accuracy, correct, total, dataset.class_to_idx


def main() -> None:
    parser = argparse.ArgumentParser(description="Evaluate a Swin FER checkpoint on an ImageFolder split.")
    parser.add_argument("--checkpoint", type=Path, required=True, help="Path to the .pt checkpoint")
    parser.add_argument("--data-dir", type=Path, required=True, help="Path to ImageFolder split directory")
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--num-workers", type=int, default=0)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    args = parser.parse_args()

    device = torch.device(args.device)
    accuracy, correct, total, class_to_idx = evaluate_checkpoint(
        checkpoint_path=args.checkpoint,
        data_dir=args.data_dir,
        batch_size=args.batch_size,
        num_workers=args.num_workers,
        device=device,
    )

    print(f"checkpoint: {args.checkpoint}")
    print(f"data_dir: {args.data_dir}")
    print(f"device: {device}")
    print(f"classes: {class_to_idx}")
    print(f"accuracy: {accuracy:.6f} ({correct}/{total})")


if __name__ == "__main__":
    main()
