from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

import timm
import torch
from torch import Tensor, nn


DEFAULT_EMOTION_LABELS: tuple[str, ...] = (
    "Angry",
    "Disgust",
    "Fear",
    "Happy",
    "Sad",
    "Surprise",
    "Neutral",
)


@dataclass(frozen=True)
class PredictionResult:
    logits: Tensor
    probabilities: Tensor
    predicted_indices: Tensor
    predicted_labels: list[str]


class CustomSwinTransformer(nn.Module):
    """Production-friendly extraction of the upstream CustomSwinTransformer.

    Source inspiration:
    `utilities/train_model.py` from
    `mujiyantosvc/Facial-Expression-Recognition-FER-for-Mental-Health-Detection-`.
    """

    def __init__(
        self,
        num_classes: int = 7,
        dropout: float = 0.6,
        pretrained: bool = True,
        checkpoint_path: str | Path | None = None,
    ) -> None:
        super().__init__()
        checkpoint_metadata = inspect_checkpoint_metadata(checkpoint_path) if checkpoint_path is not None else None
        inferred_num_classes = (
            checkpoint_metadata["num_classes"]
            if checkpoint_metadata is not None and checkpoint_metadata.get("num_classes") is not None
            else num_classes
        )

        self.num_classes = inferred_num_classes
        self.dropout = dropout
        self.backbone_name = (
            checkpoint_metadata["backbone_name"]
            if checkpoint_metadata is not None
            else "swin_base_patch4_window7_224"
        )
        self.head_style = checkpoint_metadata["head_style"] if checkpoint_metadata is not None else "custom_mlp"

        self.backbone = timm.create_model(
            self.backbone_name,
            pretrained=pretrained and checkpoint_metadata is None,
            num_classes=0,
        )
        if self.head_style == "direct":
            self.classifier = nn.Linear(self.backbone.num_features, self.num_classes)
        else:
            self.classifier = nn.Sequential(
                nn.Linear(self.backbone.num_features, 512),
                nn.ReLU(inplace=True),
                nn.Dropout(p=dropout),
                nn.Linear(512, self.num_classes),
            )

        if checkpoint_path is not None:
            self.load_checkpoint(checkpoint_path)

    def forward(self, inputs: Tensor) -> Tensor:
        features = self.backbone(inputs)
        return self.classifier(features)

    def load_checkpoint(
        self,
        checkpoint_path: str | Path,
        map_location: str | torch.device | None = None,
        strict: bool = True,
    ) -> dict:
        checkpoint = torch.load(checkpoint_path, map_location=map_location)
        state_dict = checkpoint.get("state_dict", checkpoint)

        if any(key.startswith("module.") for key in state_dict):
            state_dict = {key.removeprefix("module."): value for key, value in state_dict.items()}

        state_dict = remap_checkpoint_state_dict(state_dict)

        self.load_state_dict(state_dict, strict=strict)
        return checkpoint

    @torch.inference_mode()
    def predict(
        self,
        inputs: Tensor,
        labels: Sequence[str] | None = None,
        device: str | torch.device | None = None,
    ) -> PredictionResult:
        self.eval()

        if inputs.ndim == 3:
            inputs = inputs.unsqueeze(0)

        target_device = torch.device(device) if device is not None else next(self.parameters()).device
        inputs = inputs.to(target_device)

        logits = self(inputs)
        probabilities = torch.softmax(logits, dim=1)
        predicted_indices = probabilities.argmax(dim=1)

        label_names = tuple(labels) if labels is not None else DEFAULT_EMOTION_LABELS
        predicted_labels = [
            label_names[index] if index < len(label_names) else str(index)
            for index in predicted_indices.detach().cpu().tolist()
        ]

        return PredictionResult(
            logits=logits.detach().cpu(),
            probabilities=probabilities.detach().cpu(),
            predicted_indices=predicted_indices.detach().cpu(),
            predicted_labels=predicted_labels,
        )


def build_swin_fer(
    num_classes: int = 7,
    dropout: float = 0.6,
    pretrained: bool = True,
    checkpoint_path: str | Path | None = None,
) -> CustomSwinTransformer:
    return CustomSwinTransformer(
        num_classes=num_classes,
        dropout=dropout,
        pretrained=pretrained,
        checkpoint_path=checkpoint_path,
    )


def inspect_checkpoint_metadata(checkpoint_path: str | Path | None) -> dict | None:
    if checkpoint_path is None:
        return None

    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    state_dict = checkpoint.get("state_dict", checkpoint)

    if not isinstance(state_dict, dict):
        return None

    if "head.fc.weight" in state_dict:
        head_weight = state_dict["head.fc.weight"]
        patch_weight = state_dict.get("patch_embed.proj.weight")
        stage2_block_ids = {
            key.split(".")[3]
            for key in state_dict
            if key.startswith("layers.2.blocks.")
        }
        backbone_name = "swin_tiny_patch4_window7_224"
        if patch_weight is not None and patch_weight.shape[0] == 128:
            backbone_name = "swin_base_patch4_window7_224"
        elif len(stage2_block_ids) == 18:
            backbone_name = "swin_small_patch4_window7_224"

        return {
            "backbone_name": backbone_name,
            "head_style": "direct",
            "num_classes": int(head_weight.shape[0]),
        }

    return {
        "backbone_name": "swin_base_patch4_window7_224",
        "head_style": "custom_mlp",
        "num_classes": None,
    }


def remap_checkpoint_state_dict(state_dict: dict[str, Tensor]) -> dict[str, Tensor]:
    if any(key.startswith("backbone.") or key.startswith("classifier.") for key in state_dict):
        return state_dict

    remapped: dict[str, Tensor] = {}
    for key, value in state_dict.items():
        if key.startswith("head.fc."):
            remapped[key.replace("head.fc.", "classifier.")] = value
        elif key.startswith("head."):
            remapped[key.replace("head.", "classifier.")] = value
        else:
            remapped[f"backbone.{key}"] = value
    return remapped
