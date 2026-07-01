from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from app.services.stress_analyzer import crop_primary_face, detect_faces
from facial_analysis.models.opengraphau_detector import OpenGraphAUDetector
from swin_fer.integration.swin_fer_infer import SwinFERInference


@dataclass(frozen=True)
class FaceCropResult:
    image: Image.Image
    face_detected: bool
    face_box: tuple[int, int, int, int] | None


class SharedFaceCropper:
    def _to_pil(self, image_input: str | Path | np.ndarray | Image.Image) -> Image.Image:
        if isinstance(image_input, Image.Image):
            return image_input.convert("RGB")
        if isinstance(image_input, np.ndarray):
            array = image_input
            if array.ndim != 3:
                raise ValueError("Expected HxWxC numpy array input")
            if array.dtype != np.uint8:
                array = np.clip(array, 0, 255).astype(np.uint8)
            return Image.fromarray(array).convert("RGB")
        return Image.open(image_input).convert("RGB")

    def crop_face(self, image_input: str | Path | np.ndarray | Image.Image) -> FaceCropResult:
        image = self._to_pil(image_input)
        image_bgr = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
        faces = detect_faces(image_bgr)

        if len(faces) == 0:
            return FaceCropResult(image=image, face_detected=False, face_box=None)

        x1, y1, width, height = max(
            (
                (
                    int(np.asarray(face["bbox"])[0]),
                    int(np.asarray(face["bbox"])[1]),
                    int(np.asarray(face["bbox"])[2] - np.asarray(face["bbox"])[0]),
                    int(np.asarray(face["bbox"])[3] - np.asarray(face["bbox"])[1]),
                )
                for face in faces
            ),
            key=lambda box: box[2] * box[3],
        )
        face_crop = crop_primary_face(image_bgr, faces)
        face_rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
        return FaceCropResult(
            image=Image.fromarray(face_rgb),
            face_detected=True,
            face_box=(x1, y1, width, height),
        )


class FacialAnalysisPipeline:
    """Inference-only combined pipeline for Swin-FER emotions + OpenGraphAU AUs."""

    def __init__(
        self,
        swin_checkpoint_path: str | Path,
        au_checkpoint_path: str | Path,
        au_backbone: str = "swin_transformer_tiny",
        au_stage: int = 1,
        device: str | None = None,
        au_threshold: float = 0.5,
    ) -> None:
        self.face_cropper = SharedFaceCropper()
        self.emotion_model = SwinFERInference(checkpoint_path=swin_checkpoint_path, device=device)
        self.au_model = OpenGraphAUDetector(
            checkpoint_path=au_checkpoint_path,
            backbone=au_backbone,
            stage=au_stage,
            device=device,
            threshold=au_threshold,
        )

    def analyze(self, image_input: str | Path | np.ndarray | Image.Image) -> dict:
        crop_result = self.face_cropper.crop_face(image_input)
        face_image = crop_result.image

        emotion_result = self.emotion_model.predict(face_image)
        au_result = self.au_model.predict(face_image)

        return {
            "face_detected": crop_result.face_detected,
            "face_box": crop_result.face_box,
            "emotion": {
                "logits": emotion_result["logits"],
                "probabilities": emotion_result["probabilities"],
                "predicted_label": emotion_result["predicted_label"],
                "predicted_index": emotion_result["predicted_index"],
            },
            "au": {
                "backbone": au_result["backbone"],
                "stage": au_result["stage"],
                "labels": au_result["labels"],
                "logits": au_result["logits"],
                "probabilities": au_result["probabilities"],
                "binary_predictions": au_result["binary_predictions"],
                "predicted_labels": au_result["predicted_labels"],
                "threshold": au_result["threshold"],
            },
        }
