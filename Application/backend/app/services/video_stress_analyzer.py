import os
from dataclasses import dataclass
from typing import List

import joblib
import numpy as np

from .stress_analyzer import analyze_image
from .stress_classifier import (
    EMOTION_FEATURE_LABELS,
    INVERSE_LABEL_MAP,
    get_ubfc_aggregated_feature_names,
)


BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
UBFC_CLASSIFIER_PATH = os.getenv(
    "UBFC_STRESS_CLASSIFIER_PATH",
    os.path.join(BASE_DIR, "outputs", "best_ubfc_stress_classifier"),
)
MIN_VALID_VIDEO_FRAMES = int(os.getenv("MIN_VALID_VIDEO_FRAMES", "5"))

_video_classifier = None


@dataclass
class VideoStressResult:
    stress_level: str
    score_percent: float
    confidence: float
    probabilities: dict
    valid_frame_count: int
    total_frame_count: int
    feature_names: List[str]
    features: List[float]
    model_name: str
    model_version: str


@dataclass
class LoadedVideoClassifier:
    model: object
    feature_names: List[str]
    id_to_label: dict
    model_name: str = "unknown"
    model_version: str = "unknown"

    def predict(self, features):
        return self.model.predict(features)

    def predict_proba(self, features):
        if not hasattr(self.model, "predict_proba"):
            raise ValueError("Loaded video classifier does not support prediction probabilities")
        return self.model.predict_proba(features)


def get_video_classifier():
    global _video_classifier
    if _video_classifier is None:
        if not os.path.isfile(f"{UBFC_CLASSIFIER_PATH}.pkl"):
            raise ValueError(
                "UBFC video stress classifier is not available. "
                f"Expected model at {UBFC_CLASSIFIER_PATH}.pkl"
            )
        payload = joblib.load(f"{UBFC_CLASSIFIER_PATH}.pkl")
        if isinstance(payload, dict) and "feature_columns" in payload:
            # Latest UBFC classifier format from train_ubfc_classifier.py.
            _video_classifier = LoadedVideoClassifier(
                model=payload["model"],
                feature_names=payload["feature_columns"],
                id_to_label={int(key): value for key, value in payload["id_to_label"].items()},
                model_name=payload.get("model_name", "unknown"),
                model_version=payload.get("label_type", "UBFC-Phys task-condition-based stress labels"),
            )
        elif isinstance(payload, dict) and "feature_names" in payload:
            # Older StressFeatureClassifier.save_model format.
            from .stress_classifier import create_stress_classifier

            classifier = create_stress_classifier()
            classifier.load_model(UBFC_CLASSIFIER_PATH)
            classifier.model_name = classifier.model_type
            classifier.model_version = "legacy StressFeatureClassifier format"
            _video_classifier = classifier
        else:
            raise ValueError("Unsupported UBFC video stress classifier file format")
    return _video_classifier


def _emotion_vector(analysis_result):
    label_to_probability = {
        str(label): float(probability)
        for label, probability in zip(
            analysis_result.emotion_features["labels"],
            analysis_result.emotion_features["probabilities"],
        )
    }
    return [label_to_probability.get(label, 0.0) for label in EMOTION_FEATURE_LABELS]


def _au_vector(analysis_result):
    probabilities = [float(value) for value in analysis_result.au_features["probabilities"]]
    if len(probabilities) != 41:
        raise ValueError(f"Expected 41 AU probabilities, got {len(probabilities)}")

    # UBFC feature CSV uses positional AU01-AU41 columns. Keep this mapping
    # isolated here so it can be replaced if the dataset AU schema changes.
    return probabilities


def extract_raw_frame_features(contents: bytes):
    analysis = analyze_image(contents)
    return _emotion_vector(analysis) + _au_vector(analysis)


def aggregate_frame_features(frame_features: List[List[float]]):
    if len(frame_features) < MIN_VALID_VIDEO_FRAMES:
        raise ValueError(
            f"At least {MIN_VALID_VIDEO_FRAMES} valid face frames are required. "
            f"Only {len(frame_features)} valid frame(s) were found."
        )

    frame_array = np.asarray(frame_features, dtype=float)
    if frame_array.ndim != 2 or frame_array.shape[1] != 48:
        raise ValueError(f"Expected frame feature matrix with 48 columns, got {frame_array.shape}")

    aggregated_features = []
    for column_index in range(frame_array.shape[1]):
        values = frame_array[:, column_index]
        aggregated_features.extend([
            float(np.mean(values)),
            float(np.max(values)),
            float(np.std(values)),
        ])

    feature_names = get_ubfc_aggregated_feature_names()
    if len(aggregated_features) != len(feature_names):
        raise ValueError("Aggregated feature count does not match UBFC classifier schema")

    return np.asarray(aggregated_features, dtype=float).reshape(1, -1), feature_names


def _probability_map(classifier, probabilities):
    classes = getattr(classifier.model, "classes_", np.arange(len(probabilities)))
    id_to_label = getattr(classifier, "id_to_label", INVERSE_LABEL_MAP)
    result = {"Low": 0.0, "Medium": 0.0, "High": 0.0}
    for class_id, probability in zip(classes, probabilities):
        label = id_to_label.get(int(class_id), INVERSE_LABEL_MAP.get(int(class_id), str(class_id)))
        result[label] = float(probability)
    return result


def _score_from_level_and_confidence(stress_level, confidence):
    normalized_level = str(stress_level or "").lower()
    bounded_confidence = max(0.0, min(1.0, float(confidence or 0.0)))

    if "high" in normalized_level:
        min_score, max_score = 70.0, 100.0
    elif "medium" in normalized_level or "moderate" in normalized_level:
        min_score, max_score = 40.0, 69.0
    else:
        min_score, max_score = 0.0, 39.0

    # The classifier decides the stress category. Confidence controls how
    # strongly the score sits inside that category's user-facing range.
    return round(min_score + ((max_score - min_score) * bounded_confidence), 1)


def analyze_video_frames(frame_contents: List[bytes]) -> VideoStressResult:
    frame_features = []
    for contents in frame_contents:
        try:
            frame_features.append(extract_raw_frame_features(contents))
        except ValueError:
            continue

    aggregated_features, feature_names = aggregate_frame_features(frame_features)
    classifier = get_video_classifier()
    if list(feature_names) != list(classifier.feature_names):
        raise ValueError("Aggregated feature schema does not match the loaded video classifier")

    prediction = int(classifier.predict(aggregated_features)[0])
    probabilities = _probability_map(classifier, classifier.predict_proba(aggregated_features)[0])
    id_to_label = getattr(classifier, "id_to_label", INVERSE_LABEL_MAP)
    stress_level = id_to_label.get(prediction, INVERSE_LABEL_MAP.get(prediction, str(prediction)))
    confidence = round(max(probabilities.values()), 3)
    score_percent = _score_from_level_and_confidence(stress_level, confidence)

    return VideoStressResult(
        stress_level=stress_level,
        score_percent=score_percent,
        confidence=confidence,
        probabilities=probabilities,
        valid_frame_count=len(frame_features),
        total_frame_count=len(frame_contents),
        feature_names=feature_names,
        features=aggregated_features.flatten().tolist(),
        model_name=getattr(classifier, "model_name", getattr(classifier, "model_type", "unknown")),
        model_version=getattr(classifier, "model_version", "unknown"),
    )
