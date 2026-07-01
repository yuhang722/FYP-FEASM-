from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Final, Sequence

import numpy as np
from PIL import Image
import torch
from torch import Tensor, nn
from torchvision import transforms

from ..config.au_labels import get_au_labels
from ._opengraphau_models import (
    VALID_SWIN_BACKBONES,
    OpenGraphAUStage1,
    OpenGraphAUStage2,
)


OPENGRAPHAU_REPO_URL: Final[str] = "https://github.com/lingjivoo/OpenGraphAU"
OPENGRAPHAU_CHECKPOINT_ROOT: Final[Path] = Path(__file__).resolve().parents[1] / "pretrained_models" / "opengraphau"
DEFAULT_STAGE1_SWIN_TINY_CHECKPOINT: Final[Path] = OPENGRAPHAU_CHECKPOINT_ROOT / "stage1" / "swin_tiny.pth"
DEFAULT_STAGE2_SWIN_TINY_CHECKPOINT: Final[Path] = OPENGRAPHAU_CHECKPOINT_ROOT / "stage2" / "swin_tiny.pth"
OPENGRAPHAU_IMAGE_MEAN: Final[tuple[float, float, float]] = (0.485, 0.456, 0.406)
OPENGRAPHAU_IMAGE_STD: Final[tuple[float, float, float]] = (0.229, 0.224, 0.225)
OPENGRAPHAU_MAIN_AU_COUNT: Final[int] = 27
OPENGRAPHAU_SUB_AU_COUNT: Final[int] = 14


@dataclass(frozen=True)
class OpenGraphAUPredictionResult:
    logits: Tensor
    probabilities: Tensor
    binary_predictions: Tensor
    labels: tuple[str, ...]
    threshold: Tensor
    backbone: str
    stage: int


def build_opengraphau_transform(img_size: int = 256, crop_size: int = 224) -> transforms.Compose:
    return transforms.Compose(
        [
            transforms.Resize(img_size),
            transforms.CenterCrop(crop_size),
            transforms.ToTensor(),
            transforms.Normalize(OPENGRAPHAU_IMAGE_MEAN, OPENGRAPHAU_IMAGE_STD),
        ]
    )


def _load_checkpoint_state_dict(checkpoint_path: Path) -> dict[str, Tensor]:
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=False)
    state_dict = checkpoint.get("state_dict", checkpoint)
    if not isinstance(state_dict, dict):
        raise ValueError(
            f"Unsupported OpenGraphAU checkpoint format at '{checkpoint_path}'. "
            "Expected a state_dict or a dict containing 'state_dict'."
        )
    if any(key.startswith("module.") for key in state_dict):
        state_dict = {key.removeprefix("module."): value for key, value in state_dict.items()}
    return state_dict


class OpenGraphAUDetector(nn.Module):
    """Inference-only OpenGraphAU wrapper around pretrained stage1/stage2 checkpoints."""

    def __init__(
        self,
        checkpoint_path: str | Path,
        backbone: str = "swin_transformer_tiny",
        stage: int = 1,
        device: str | torch.device | None = None,
        threshold: float | Sequence[float] = 0.5,
        img_size: int = 256,
        crop_size: int = 224,
        neighbor_num: int = 4,
        metric: str = "dots",
    ) -> None:
        super().__init__()
        if backbone not in VALID_SWIN_BACKBONES:
            raise ValueError(
                f"Unsupported OpenGraphAU backbone '{backbone}'. "
                f"Expected one of {VALID_SWIN_BACKBONES}."
            )
        if stage not in (1, 2):
            raise ValueError("OpenGraphAU stage must be 1 or 2.")

        self.checkpoint_path = Path(checkpoint_path)
        if not self.checkpoint_path.exists():
            raise FileNotFoundError(
                f"OpenGraphAU checkpoint not found at '{self.checkpoint_path}'. "
                "Download a pretrained checkpoint from the OpenGraphAU README and place it locally. "
                f"Repo: {OPENGRAPHAU_REPO_URL}"
            )

        self.device = torch.device(device or ("cuda" if torch.cuda.is_available() else "cpu"))
        self.backbone = backbone
        self.stage = stage
        self.labels = get_au_labels()
        self.transform = build_opengraphau_transform(img_size=img_size, crop_size=crop_size)
        self.model = self._build_model(backbone=backbone, stage=stage, neighbor_num=neighbor_num, metric=metric).to(self.device)
        self._load_weights()
        self.model.eval()
        self.threshold = self._build_threshold_tensor(threshold)

    def _build_model(self, backbone: str, stage: int, neighbor_num: int, metric: str) -> nn.Module:
        if stage == 1:
            return OpenGraphAUStage1(
                num_main_classes=OPENGRAPHAU_MAIN_AU_COUNT,
                num_sub_classes=OPENGRAPHAU_SUB_AU_COUNT,
                backbone=backbone,
                neighbor_num=neighbor_num,
                metric=metric,
            )
        return OpenGraphAUStage2(
            num_main_classes=OPENGRAPHAU_MAIN_AU_COUNT,
            num_sub_classes=OPENGRAPHAU_SUB_AU_COUNT,
            backbone=backbone,
        )

    def _load_weights(self) -> None:
        state_dict = _load_checkpoint_state_dict(self.checkpoint_path)
        missing, unexpected = self.model.load_state_dict(state_dict, strict=False)
        if missing:
            raise RuntimeError(
                f"OpenGraphAU checkpoint at '{self.checkpoint_path}' is missing model keys: {missing}"
            )
        if unexpected:
            raise RuntimeError(
                f"OpenGraphAU checkpoint at '{self.checkpoint_path}' has unexpected keys: {unexpected}"
            )

    def _build_threshold_tensor(self, threshold: float | Sequence[float]) -> Tensor:
        if isinstance(threshold, (int, float)):
            return torch.full((len(self.labels),), float(threshold), dtype=torch.float32)
        values = torch.tensor(list(threshold), dtype=torch.float32)
        if values.numel() != len(self.labels):
            raise ValueError(f"Threshold sequence must have {len(self.labels)} values, got {values.numel()}.")
        return values

    def _load_pil_image(self, image_or_path: str | Path | Image.Image | np.ndarray) -> Image.Image:
        if isinstance(image_or_path, Image.Image):
            return image_or_path.convert("RGB")
        if isinstance(image_or_path, np.ndarray):
            array = image_or_path
            if array.ndim != 3:
                raise ValueError("Expected HxWxC numpy array input for OpenGraphAU inference.")
            if array.dtype != np.uint8:
                array = np.clip(array, 0, 255).astype(np.uint8)
            return Image.fromarray(array).convert("RGB")
        return Image.open(image_or_path).convert("RGB")

    def preprocess(self, image_or_path: str | Path | Image.Image | np.ndarray) -> Tensor:
        image = self._load_pil_image(image_or_path)
        return self.transform(image)

    def preprocess_batch(self, images: Sequence[str | Path | Image.Image | np.ndarray]) -> Tensor:
        if not images:
            raise ValueError("At least one image is required for OpenGraphAU batch inference.")
        return torch.stack([self.preprocess(image) for image in images], dim=0)

    @torch.inference_mode()
    def predict_tensor(self, batch_tensor: Tensor, threshold: float | Sequence[float] | None = None) -> OpenGraphAUPredictionResult:
        if batch_tensor.ndim == 3:
            batch_tensor = batch_tensor.unsqueeze(0)
        batch_tensor = batch_tensor.to(self.device)
        logits = self.model(batch_tensor)

        # The upstream demo/test scripts threshold model outputs directly at 0.5.
        # We clamp to [0, 1] to expose a stable probability-like tensor without
        # changing the repo's inference convention.
        probabilities = logits.clamp(0.0, 1.0)
        threshold_tensor = self._build_threshold_tensor(threshold) if threshold is not None else self.threshold.clone()
        threshold_tensor = threshold_tensor.to(probabilities.device)
        binary_predictions = (probabilities >= threshold_tensor.unsqueeze(0)).to(torch.int64)
        return OpenGraphAUPredictionResult(
            logits=logits.detach().cpu(),
            probabilities=probabilities.detach().cpu(),
            binary_predictions=binary_predictions.detach().cpu(),
            labels=self.labels,
            threshold=threshold_tensor.detach().cpu(),
            backbone=self.backbone,
            stage=self.stage,
        )

    @torch.inference_mode()
    def predict(self, image_or_path: str | Path | Image.Image | np.ndarray, threshold: float | Sequence[float] | None = None) -> dict:
        result = self.predict_tensor(self.preprocess(image_or_path), threshold=threshold)
        return self._result_to_dict(result, squeeze_batch=True)

    @torch.inference_mode()
    def predict_batch(self, images: Sequence[str | Path | Image.Image | np.ndarray], threshold: float | Sequence[float] | None = None) -> dict:
        result = self.predict_tensor(self.preprocess_batch(images), threshold=threshold)
        return self._result_to_dict(result, squeeze_batch=False)

    def _result_to_dict(self, result: OpenGraphAUPredictionResult, squeeze_batch: bool) -> dict:
        logits = result.logits
        probabilities = result.probabilities
        binary_predictions = result.binary_predictions

        if squeeze_batch and logits.shape[0] == 1:
            logits_list = logits[0].tolist()
            probabilities_list = probabilities[0].tolist()
            binary_predictions_list = binary_predictions[0].tolist()
            predicted_labels = [label for label, flag in zip(result.labels, binary_predictions[0].tolist()) if flag == 1]
        else:
            logits_list = logits.tolist()
            probabilities_list = probabilities.tolist()
            binary_predictions_list = binary_predictions.tolist()
            predicted_labels = [
                [label for label, flag in zip(result.labels, sample) if flag == 1]
                for sample in binary_predictions.tolist()
            ]

        return {
            "labels": list(result.labels),
            "logits": logits_list,
            "probabilities": probabilities_list,
            "binary_predictions": binary_predictions_list,
            "predicted_labels": predicted_labels,
            "threshold": result.threshold.tolist(),
            "backbone": result.backbone,
            "stage": result.stage,
        }
