from dataclasses import dataclass
import logging
import os
import math
import urllib.request
import cv2
import numpy as np
from PIL import Image
import torch

from .model_runtime import get_device, set_model_loaded, set_model_source
from facial_analysis.models.opengraphau_detector import OpenGraphAUDetector
from swin_fer.integration.swin_fer_infer import SwinFERInference


MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024
BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
FACE_LANDMARKER_MODEL_PATH = os.path.join(BASE_DIR, "model_weights", "mediapipe", "face_landmarker.task")
FACE_LANDMARKER_MODEL_URL = os.getenv(
    "FACE_LANDMARKER_MODEL_URL",
    "https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task",
)
FACE_MESH_MIN_DETECTION_CONFIDENCE = float(os.getenv("FACE_MESH_MIN_DETECTION_CONFIDENCE", "0.65"))
MIN_FACE_SIZE_PX = 64
MIN_FACE_AREA_RATIO = 0.02
MIN_EYE_DISTANCE_RATIO = 0.18
MAX_ROLL_ANGLE_DEGREES = 25.0
MIN_BORDER_MARGIN_PX = 2
MIN_NOSE_TO_EYE_OFFSET_PX = 6
LEFT_EYE_LANDMARKS = (33, 133, 159, 145)
RIGHT_EYE_LANDMARKS = (362, 263, 386, 374)
NOSE_TIP_LANDMARK = 1
MOUTH_LEFT_LANDMARK = 61
MOUTH_RIGHT_LANDMARK = 291
_swin_fer_infer = None
_opengraphau_detector = None
_face_detector = None
logger = logging.getLogger(__name__)
DEFAULT_PRETRAINED_CHECKPOINT_PATH = os.path.join(
    
    BASE_DIR,
    "pretrained_models",
    "swin_fer_pretrained.pt",
)
PRETRAINED_CHECKPOINT_ENV_VAR = "SWIN_FER_CHECKPOINT_PATH"
DEFAULT_OPENGRAPHAU_CHECKPOINT_PATH = os.path.join(
    BASE_DIR,
    "facial_analysis",
    "pretrained_models",
    "opengraphau",
    "stage1",
    "swin_tiny.pth",
)
OPENGRAPHAU_CHECKPOINT_ENV_VAR = "OPENGRAPHAU_CHECKPOINT_PATH"
OPENGRAPHAU_BACKBONE_ENV_VAR = "OPENGRAPHAU_BACKBONE"
OPENGRAPHAU_STAGE_ENV_VAR = "OPENGRAPHAU_STAGE"
CHECKPOINT_SEARCH_DIRS = (
    "checkpoints_real_train",
    "checkpoints_weighted",
)
CHECKPOINT_FALLBACK_DIRS = (
    "checkpoints_real_test",
)
MIN_BACKBONE_RESPONSE_DELTA = 0.01


def get_face_detector():
    global _face_detector
    if _face_detector is None:
        try:
            import mediapipe as mp
        except ImportError as exc:
            raise ValueError(
                "MediaPipe face detection dependencies are not installed. "
                "Install 'mediapipe' to use the new detector."
            ) from exc

        if not os.path.isfile(FACE_LANDMARKER_MODEL_PATH):
            os.makedirs(os.path.dirname(FACE_LANDMARKER_MODEL_PATH), exist_ok=True)
            try:
                urllib.request.urlretrieve(FACE_LANDMARKER_MODEL_URL, FACE_LANDMARKER_MODEL_PATH)
            except Exception as exc:
                raise ValueError(
                    "Failed to download the MediaPipe face landmarker model. "
                    f"Download it manually from {FACE_LANDMARKER_MODEL_URL} "
                    f"and place it at {FACE_LANDMARKER_MODEL_PATH}."
                ) from exc

        BaseOptions = mp.tasks.BaseOptions
        VisionRunningMode = mp.tasks.vision.RunningMode
        FaceLandmarker = mp.tasks.vision.FaceLandmarker
        FaceLandmarkerOptions = mp.tasks.vision.FaceLandmarkerOptions

        options = FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=FACE_LANDMARKER_MODEL_PATH),
            running_mode=VisionRunningMode.IMAGE,
            num_faces=2,
            min_face_detection_confidence=FACE_MESH_MIN_DETECTION_CONFIDENCE,
            min_face_presence_confidence=FACE_MESH_MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=FACE_MESH_MIN_DETECTION_CONFIDENCE,
            output_face_blendshapes=False,
            output_facial_transformation_matrixes=False,
        )
        _face_detector = FaceLandmarker.create_from_options(options)
        set_model_loaded("face_detector", True)
        set_model_source("face_detector", FACE_LANDMARKER_MODEL_PATH)
        logger.info("Loaded MediaPipe Face Landmarker from %s", FACE_LANDMARKER_MODEL_PATH)
    return _face_detector


@dataclass
class StressAnalysisResult:
    emotion_features: dict  # 7 emotion probabilities
    au_features: dict       # 41 action unit probabilities


def decode_image(contents: bytes):
    if not contents:
        raise ValueError("Uploaded image is empty")
    if len(contents) > MAX_IMAGE_SIZE_BYTES:
        raise ValueError("Image file is too large. Please upload an image under 5MB")

    image_array = np.frombuffer(contents, dtype=np.uint8)
    image = cv2.imdecode(image_array, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("Invalid image file. Please upload a valid JPG or PNG image")

    return image


def detect_faces(image):
    faces = detect_face_candidates(image)
    return [face for face in faces if _is_valid_face_candidate(image, face)]


def detect_face_candidates(image):
    detector = get_face_detector()
    rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
    import mediapipe as mp

    mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb_image)
    results = detector.detect(mp_image)
    if not results.face_landmarks:
        return []

    return [_build_face_candidate(image, landmarks) for landmarks in results.face_landmarks]


def _extract_face_box(face):
    bbox = getattr(face, "bbox", None)
    if bbox is None and isinstance(face, dict):
        bbox = face.get("bbox")
    values = np.asarray(bbox if bbox is not None else face).astype(float).flatten()
    if values.size >= 4:
        x1, y1, x2, y2 = values[:4]
        return int(x1), int(y1), int(x2 - x1), int(y2 - y1)
    raise ValueError("Invalid face detection result")


def _mean_landmark(points, indices):
    return np.mean(points[list(indices)], axis=0)


def _build_face_candidate(image, face_landmarks):
    image_height, image_width = image.shape[:2]
    landmark_items = getattr(face_landmarks, "landmark", face_landmarks)
    points = np.array(
        [[landmark.x * image_width, landmark.y * image_height] for landmark in landmark_items],
        dtype=np.float32,
    )
    x1 = float(np.min(points[:, 0]))
    y1 = float(np.min(points[:, 1]))
    x2 = float(np.max(points[:, 0]))
    y2 = float(np.max(points[:, 1]))

    keypoints = np.array(
        [
            _mean_landmark(points, LEFT_EYE_LANDMARKS),
            _mean_landmark(points, RIGHT_EYE_LANDMARKS),
            points[NOSE_TIP_LANDMARK],
            points[MOUTH_LEFT_LANDMARK],
            points[MOUTH_RIGHT_LANDMARK],
        ],
        dtype=np.float32,
    )

    return {
        "bbox": np.array([x1, y1, x2, y2], dtype=np.float32),
        "kps": keypoints,
        "landmarks": points,
        "det_score": 1.0,
    }


def _get_face_keypoints(face):
    if isinstance(face, dict):
        keypoints = face.get("kps")
    else:
        keypoints = getattr(face, "kps", None)
    if keypoints is None:
        return None
    keypoints = np.asarray(keypoints, dtype=np.float32)
    if keypoints.shape[0] < 5:
        return None
    return keypoints[:5]


def _compute_roll_angle(left_eye, right_eye):
    delta_x = float(right_eye[0] - left_eye[0])
    delta_y = float(right_eye[1] - left_eye[1])
    if abs(delta_x) < 1e-6:
        return 90.0
    return abs(math.degrees(math.atan2(delta_y, delta_x)))


def _is_valid_face_candidate(image, face):
    x, y, w, h = _extract_face_box(face)
    if w < MIN_FACE_SIZE_PX or h < MIN_FACE_SIZE_PX:
        return False

    image_area = float(image.shape[0] * image.shape[1])
    face_area_ratio = (w * h) / image_area
    if face_area_ratio < MIN_FACE_AREA_RATIO:
        return False

    aspect_ratio = w / max(h, 1)
    if not 0.55 <= aspect_ratio <= 1.8:
        return False

    det_score = getattr(face, "det_score", None)
    if det_score is None and isinstance(face, dict):
        det_score = face.get("det_score")

    image_height, image_width = image.shape[:2]
    if x <= MIN_BORDER_MARGIN_PX or y <= MIN_BORDER_MARGIN_PX:
        return False
    if x + w >= image_width - MIN_BORDER_MARGIN_PX or y + h >= image_height - MIN_BORDER_MARGIN_PX:
        return False

    keypoints = _get_face_keypoints(face)
    if keypoints is None:
        return False
    if np.any(np.isnan(keypoints)) or np.any(np.isinf(keypoints)):
        return False

    if np.any(keypoints[:, 0] < 0) or np.any(keypoints[:, 1] < 0):
        return False
    if np.any(keypoints[:, 0] >= image_width) or np.any(keypoints[:, 1] >= image_height):
        return False

    left_eye, right_eye, nose, mouth_left, mouth_right = keypoints
    eye_distance = float(np.linalg.norm(right_eye - left_eye))
    if eye_distance < max(MIN_FACE_SIZE_PX * 0.25, w * MIN_EYE_DISTANCE_RATIO):
        return False
    if nose[1] <= ((left_eye[1] + right_eye[1]) / 2.0 + MIN_NOSE_TO_EYE_OFFSET_PX):
        return False
    if mouth_left[1] <= nose[1] or mouth_right[1] <= nose[1]:
        return False

    roll_angle = _compute_roll_angle(left_eye, right_eye)
    if roll_angle > MAX_ROLL_ANGLE_DEGREES:
        return False

    x2 = x + w
    y2 = y + h
    for point_x, point_y in keypoints:
        if point_x <= x or point_x >= x2 or point_y <= y or point_y >= y2:
            return False

    landmarks = np.asarray(face.get("landmarks"), dtype=np.float32) if isinstance(face, dict) else None
    if landmarks is None or landmarks.size == 0:
        return False
    if np.any(landmarks[:, 0] <= 0) or np.any(landmarks[:, 1] <= 0):
        return False
    if np.any(landmarks[:, 0] >= image_width) or np.any(landmarks[:, 1] >= image_height):
        return False

    return True


def crop_primary_face(image, faces):
    x, y, w, h = max((_extract_face_box(face) for face in faces), key=lambda box: box[2] * box[3])

    padding = int(max(w, h) * 0.18)
    x1 = max(x - padding, 0)
    y1 = max(y - padding, 0)
    x2 = min(x + w + padding, image.shape[1])
    y2 = min(y + h + padding, image.shape[0])

    face_crop = image[y1:y2, x1:x2]
    if face_crop.size == 0:
        raise ValueError("Failed to crop detected face")
    return face_crop


def get_swin_fer_inference():
    global _swin_fer_infer
    if _swin_fer_infer is None:
        checkpoint_path = select_best_checkpoint_path()
        if checkpoint_path is None:
            raise ValueError("Swin-FER checkpoint is not available on the server")
        _swin_fer_infer = SwinFERInference(
            checkpoint_path,
            device=get_device(),
        )
        set_model_loaded("swin_fer", True)
        set_model_source("swin_fer", checkpoint_path)
        logger.info("Loaded Swin-FER checkpoint from %s", checkpoint_path)
    return _swin_fer_infer


def get_opengraphau_detector():
    global _opengraphau_detector
    if _opengraphau_detector is None:
        checkpoint_path = os.getenv(OPENGRAPHAU_CHECKPOINT_ENV_VAR, DEFAULT_OPENGRAPHAU_CHECKPOINT_PATH)
        if not os.path.isfile(checkpoint_path):
            raise ValueError(
                "OpenGraphAU checkpoint is not available on the server. "
                "Place it at backend/facial_analysis/pretrained_models/opengraphau/stage1/swin_tiny.pth "
                "or set OPENGRAPHAU_CHECKPOINT_PATH."
            )

        backbone = os.getenv(OPENGRAPHAU_BACKBONE_ENV_VAR, "swin_transformer_tiny")
        try:
            stage = int(os.getenv(OPENGRAPHAU_STAGE_ENV_VAR, "1"))
        except ValueError as exc:
            raise ValueError("OPENGRAPHAU_STAGE must be an integer value like 1 or 2") from exc

        _opengraphau_detector = OpenGraphAUDetector(
            checkpoint_path=checkpoint_path,
            backbone=backbone,
            stage=stage,
            device=get_device(),
        )
        set_model_loaded("opengraphau", True)
        set_model_source("opengraphau", checkpoint_path)
        logger.info("Loaded OpenGraphAU checkpoint from %s", checkpoint_path)
    return _opengraphau_detector


def score_from_emotions(probabilities, labels):
    normalized_labels = [str(label).lower() for label in labels]
    probability_values = np.asarray(probabilities, dtype=np.float32).flatten().tolist()
    emotion_scores = dict(zip(normalized_labels, probability_values))

    weights = {
        "fear": 30.0,
        "sad": 24.0,
        "angry": 22.0,
        "disgust": 12.0,
        "neutral": 10.0,
        "surprise": 6.0,
        "happy": -18.0,
    }

    raw_score = sum(emotion_scores.get(label, 0.0) * weight for label, weight in weights.items())
    min_score = min(weights.values())
    max_score = max(weights.values())
    normalized_score = ((raw_score - min_score) / (max_score - min_score)) * 100.0

    return round(max(0.0, min(100.0, normalized_score)), 1), emotion_scores


def classify_stress(score):
    if score >= 70:
        return "High"
    if score >= 40:
        return "Moderate"
    return "Low"


def build_explanation(level, emotion_scores):
    top_emotions = sorted(emotion_scores.items(), key=lambda item: item[1], reverse=True)[:2]
    emotion_text = ", ".join(f"{label} {score * 100:.1f}%" for label, score in top_emotions)

    if level == "High":
        prefix = "High stress estimate based on the strongest facial expression signals."
    elif level == "Moderate":
        prefix = "Moderate stress estimate based on mixed facial expression signals."
    else:
        prefix = "Low stress estimate based on the current facial expression pattern."

    return f"{prefix} Top emotions: {emotion_text}."


def validate_image(contents: bytes):
    image = decode_image(contents)
    face_candidates = detect_face_candidates(image)

    if len(face_candidates) == 0:
        raise ValueError("No face detected. Please upload a clear front-facing photo")
    if len(face_candidates) > 1:
        raise ValueError("Multiple faces detected. Please upload an image with exactly one clear face")

    faces = [face for face in face_candidates if _is_valid_face_candidate(image, face)]

    if len(faces) == 0:
        raise ValueError("No clear full face detected. Please upload an image with one visible front-facing face")

    return image, faces


def analyze_image(contents: bytes) -> StressAnalysisResult:
    image, faces = validate_image(contents)
    face_crop = crop_primary_face(image, faces)
    face_rgb = cv2.cvtColor(face_crop, cv2.COLOR_BGR2RGB)
    face_image = Image.fromarray(face_rgb)

    infer = get_swin_fer_inference()
    prediction = infer.predict(face_image)
    au_detector = get_opengraphau_detector()
    au_prediction = au_detector.predict(face_image)

    # Extract 7 emotion features with probabilities
    emotion_features = {
        "labels": list(infer.labels),  # 7 emotion labels
        "probabilities": prediction["probabilities"],  # 7 emotion probabilities
    }

    # Extract 41 action unit features with probabilities
    au_features = {
        "labels": au_prediction["labels"],  # 41 AU labels
        "probabilities": au_prediction["probabilities"],  # 41 AU probabilities
    }

    return StressAnalysisResult(
        emotion_features=emotion_features,
        au_features=au_features,
    )


def _iter_checkpoint_candidates():
    explicit_candidates = []
    configured_checkpoint_path = os.getenv(PRETRAINED_CHECKPOINT_ENV_VAR)
    if configured_checkpoint_path:
        explicit_candidates.append(configured_checkpoint_path)
    explicit_candidates.append(DEFAULT_PRETRAINED_CHECKPOINT_PATH)

    seen_paths = set()
    for checkpoint_path in explicit_candidates:
        normalized_path = os.path.normcase(os.path.abspath(checkpoint_path))
        if normalized_path in seen_paths or not os.path.isfile(checkpoint_path):
            continue
        seen_paths.add(normalized_path)
        yield "pretrained", checkpoint_path

    search_dirs = CHECKPOINT_SEARCH_DIRS + CHECKPOINT_FALLBACK_DIRS
    for directory_name in search_dirs:
        directory_path = os.path.join(BASE_DIR, directory_name)
        if not os.path.isdir(directory_path):
            continue
        for entry in os.scandir(directory_path):
            if entry.is_file() and entry.name.endswith(".pt"):
                normalized_path = os.path.normcase(os.path.abspath(entry.path))
                if normalized_path in seen_paths:
                    continue
                seen_paths.add(normalized_path)
                yield directory_name, entry.path


def _read_checkpoint_metric(checkpoint_path: str):
    try:
        checkpoint = torch.load(checkpoint_path, map_location="cpu")
    except Exception as exc:
        logger.warning("Skipping unreadable checkpoint %s: %s", checkpoint_path, exc)
        return None

    if not isinstance(checkpoint, dict):
        return None

    metrics = checkpoint.get("metrics")
    if not isinstance(metrics, dict):
        return None

    best_val_acc = metrics.get("best_val_acc")
    if isinstance(best_val_acc, (int, float)):
        return float(best_val_acc)
    return None


def _checkpoint_is_responsive(checkpoint_path: str) -> bool:
    from swin_fer.models.swin_fer import CustomSwinTransformer

    try:
        model = CustomSwinTransformer(
            num_classes=7,
            pretrained=False,
            checkpoint_path=checkpoint_path,
        )
        model.eval()
        with torch.inference_mode():
            zero_features = model.backbone(torch.zeros(1, 3, 224, 224))
            one_features = model.backbone(torch.ones(1, 3, 224, 224))
        response_delta = (zero_features - one_features).abs().max().item()
    except Exception as exc:
        logger.warning("Skipping unusable checkpoint %s: %s", checkpoint_path, exc)
        return False

    if response_delta < MIN_BACKBONE_RESPONSE_DELTA:
        logger.warning(
            "Skipping collapsed checkpoint %s. Backbone response delta %.6f is below %.6f.",
            checkpoint_path,
            response_delta,
            MIN_BACKBONE_RESPONSE_DELTA,
        )
        return False

    return True


def select_best_checkpoint_path():
    explicit_candidates = []
    ranked_candidates = []
    fallback_candidates = []

    for directory_name, checkpoint_path in _iter_checkpoint_candidates():
        if not _checkpoint_is_responsive(checkpoint_path):
            continue

        metric = _read_checkpoint_metric(checkpoint_path)
        candidate = (metric if metric is not None else float("-inf"), checkpoint_path)
        if directory_name == "pretrained":
            explicit_candidates.append(candidate)
        elif directory_name in CHECKPOINT_SEARCH_DIRS:
            ranked_candidates.append(candidate)
        else:
            fallback_candidates.append(candidate)

    for candidates in (explicit_candidates, ranked_candidates, fallback_candidates):
        if candidates:
            candidates.sort(key=lambda item: item[0], reverse=True)
            return candidates[0][1]

    return None
