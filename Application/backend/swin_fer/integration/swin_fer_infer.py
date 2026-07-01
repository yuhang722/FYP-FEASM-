from __future__ import annotations

from pathlib import Path
from typing import Sequence

from PIL import Image
import torch
from torchvision import transforms

from ..models.swin_fer import CustomSwinTransformer, DEFAULT_EMOTION_LABELS


def build_inference_transform() -> transforms.Compose:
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


class SwinFERInference:
    def __init__(
        self,
        checkpoint_path: str | Path,
        labels: Sequence[str] | None = None,
        device: str | torch.device | None = None,
        pretrained_backbone: bool = False,
        dropout: float = 0.6,
    ) -> None:
        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        checkpoint = torch.load(checkpoint_path, map_location="cpu")
        checkpoint_labels = None
        if labels is None and isinstance(checkpoint, dict) and "class_to_idx" in checkpoint:
            sorted_items = sorted(checkpoint["class_to_idx"].items(), key=lambda item: item[1])
            checkpoint_labels = tuple(label for label, _ in sorted_items)

        self.labels = tuple(labels or checkpoint_labels or DEFAULT_EMOTION_LABELS)
        self.transform = build_inference_transform()
        self.model = CustomSwinTransformer(
            num_classes=len(self.labels),
            dropout=dropout,
            pretrained=pretrained_backbone,
            checkpoint_path=checkpoint_path,
        ).to(self.device)
        self.model.eval()

    def _load_image(self, image_or_path: str | Path | Image.Image) -> Image.Image:
        if isinstance(image_or_path, Image.Image):
            return image_or_path.convert("RGB")
        return Image.open(image_or_path).convert("RGB")

    @torch.inference_mode()
    def predict(self, image_or_path: str | Path | Image.Image) -> dict:
        image = self._load_image(image_or_path)
        tensor = self.transform(image).unsqueeze(0).to(self.device)
        result = self.model.predict(tensor, labels=self.labels, device=self.device)

        logits = result.logits.squeeze(0).tolist()
        probabilities = result.probabilities.squeeze(0).tolist()
        predicted_index = int(result.predicted_indices.item())

        return {
            "logits": logits,
            "probabilities": probabilities,
            "predicted_index": predicted_index,
            "predicted_label": result.predicted_labels[0],
        }
