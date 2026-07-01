from __future__ import annotations

import argparse
from collections import Counter
import json
import logging
from pathlib import Path
import sys

import torch
from torch import Tensor, nn
from torch.optim import AdamW
from torch.utils.data import DataLoader
from torchvision import datasets, transforms
from tqdm import tqdm


if __package__ is None or __package__ == "":
    sys.path.append(str(Path(__file__).resolve().parents[2]))
    from swin_fer.models.swin_fer import CustomSwinTransformer
else:
    from ..models.swin_fer import CustomSwinTransformer


def build_transforms(train: bool) -> transforms.Compose:
    steps: list[transforms.Transform] = [
        transforms.Grayscale(num_output_channels=3),
        transforms.Resize((224, 224)),
    ]
    if train:
        steps.extend(
            [
                transforms.RandomHorizontalFlip(),
                transforms.RandomRotation(degrees=10),
            ]
        )
    steps.extend(
        [
            transforms.ToTensor(),
            transforms.Normalize(
                mean=[0.485, 0.456, 0.406],
                std=[0.229, 0.224, 0.225],
            ),
        ]
    )
    return transforms.Compose(steps)


def create_dataloader(
    root: Path,
    batch_size: int,
    train: bool,
    num_workers: int,
) -> DataLoader:
    dataset = datasets.ImageFolder(root=str(root), transform=build_transforms(train=train))
    return DataLoader(
        dataset,
        batch_size=batch_size,
        shuffle=train,
        num_workers=num_workers,
        pin_memory=torch.cuda.is_available(),
    )


def build_class_weights(dataset: datasets.ImageFolder, device: torch.device) -> Tensor:
    counts = Counter(dataset.targets)
    num_classes = len(dataset.classes)
    total_samples = len(dataset.targets)

    weights = []
    for class_index in range(num_classes):
        class_count = counts.get(class_index, 0)
        if class_count == 0:
            weights.append(0.0)
        else:
            weights.append(total_samples / (num_classes * class_count))

    return torch.tensor(weights, dtype=torch.float32, device=device)


def run_epoch(
    model: nn.Module,
    dataloader: DataLoader,
    criterion: nn.Module,
    device: torch.device,
    optimizer: torch.optim.Optimizer | None = None,
) -> tuple[float, float]:
    training = optimizer is not None
    model.train(training)

    total_loss = 0.0
    total_correct = 0
    total_samples = 0

    description = "Training" if training else "Validation"
    progress = tqdm(dataloader, desc=description, leave=False)

    for images, labels in progress:
        images = images.to(device, non_blocking=True)
        labels = labels.to(device, non_blocking=True)

        if training:
            optimizer.zero_grad(set_to_none=True)

        with torch.set_grad_enabled(training):
            logits = model(images)
            loss = criterion(logits, labels)
            if training:
                loss.backward()
                optimizer.step()

        batch_size = labels.size(0)
        total_loss += loss.item() * batch_size
        total_correct += (logits.argmax(dim=1) == labels).sum().item()
        total_samples += batch_size

        progress.set_postfix(
            loss=f"{total_loss / total_samples:.4f}",
            acc=f"{total_correct / total_samples:.4f}",
        )

    return total_loss / total_samples, total_correct / total_samples


def save_checkpoint(
    checkpoint_path: Path,
    model: nn.Module,
    optimizer: torch.optim.Optimizer,
    epoch: int,
    metrics: dict,
    class_to_idx: dict[str, int],
) -> None:
    checkpoint_path.parent.mkdir(parents=True, exist_ok=True)
    torch.save(
        {
            "epoch": epoch,
            "state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "metrics": metrics,
            "class_to_idx": class_to_idx,
        },
        checkpoint_path,
    )


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Train the extracted Swin-FER model.")
    parser.add_argument("--data-dir", type=Path, required=True, help="ImageFolder root with train/val folders")
    parser.add_argument("--epochs", type=int, default=10)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--learning-rate", type=float, default=1e-4)
    parser.add_argument("--dropout", type=float, default=0.6)
    parser.add_argument("--num-workers", type=int, default=4)
    parser.add_argument("--pretrained", action="store_true", help="Use timm pretrained ImageNet weights")
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--output-dir", type=Path, default=Path("checkpoints"))
    parser.add_argument("--checkpoint-name", default="swin_fer_best.pt")
    parser.add_argument("--log-file", type=Path, default=None)
    return parser


def configure_logging(log_file: Path | None) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler()]
    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(logging.FileHandler(log_file, encoding="utf-8"))

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=handlers,
    )


def main() -> None:
    args = build_arg_parser().parse_args()
    configure_logging(args.log_file)

    train_dir = args.data_dir / "train"
    val_dir = args.data_dir / "val"
    if not train_dir.exists() or not val_dir.exists():
        raise FileNotFoundError(f"Expected train/val folders under {args.data_dir}")

    train_loader = create_dataloader(train_dir, args.batch_size, train=True, num_workers=args.num_workers)
    val_loader = create_dataloader(val_dir, args.batch_size, train=False, num_workers=args.num_workers)

    class_to_idx = train_loader.dataset.class_to_idx
    device = torch.device(args.device)
    model = CustomSwinTransformer(
        num_classes=len(class_to_idx),
        dropout=args.dropout,
        pretrained=args.pretrained,
    ).to(device)

    class_weights = build_class_weights(train_loader.dataset, device)
    criterion = nn.CrossEntropyLoss(weight=class_weights)
    optimizer = AdamW(model.parameters(), lr=args.learning_rate)

    best_val_acc = 0.0
    history: list[dict[str, float]] = []
    checkpoint_path = args.output_dir / args.checkpoint_name

    logging.info("Classes: %s", json.dumps(class_to_idx, indent=2))
    logging.info("Training on %s", device)
    logging.info("Class weights: %s", [round(weight, 4) for weight in class_weights.detach().cpu().tolist()])

    for epoch in range(1, args.epochs + 1):
        train_loss, train_acc = run_epoch(model, train_loader, criterion, device, optimizer=optimizer)
        val_loss, val_acc = run_epoch(model, val_loader, criterion, device, optimizer=None)

        epoch_metrics = {
            "epoch": epoch,
            "train_loss": train_loss,
            "train_acc": train_acc,
            "val_loss": val_loss,
            "val_acc": val_acc,
        }
        history.append(epoch_metrics)

        logging.info(
            "Epoch %d/%d | train_loss=%.4f train_acc=%.4f | val_loss=%.4f val_acc=%.4f",
            epoch,
            args.epochs,
            train_loss,
            train_acc,
            val_loss,
            val_acc,
        )

        if val_acc >= best_val_acc:
            best_val_acc = val_acc
            save_checkpoint(
                checkpoint_path=checkpoint_path,
                model=model,
                optimizer=optimizer,
                epoch=epoch,
                metrics={"best_val_acc": best_val_acc, "history": history},
                class_to_idx=class_to_idx,
            )
            logging.info("Saved checkpoint to %s", checkpoint_path)


if __name__ == "__main__":
    main()
