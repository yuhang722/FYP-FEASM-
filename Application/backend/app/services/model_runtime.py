import torch
import os


DEVICE = torch.device("cuda" if torch.cuda.is_available() else "cpu")
MODEL_LOAD_STATE = {
    "face_detector": False,
    "swin_fer": False,
    "opengraphau": False,
    "vl_fau": False,
}
MODEL_SOURCE_STATE = {
    "face_detector_checkpoint": None,
    "swin_fer_checkpoint": None,
    "opengraphau_checkpoint": None,
}


def get_device():
    return DEVICE


def get_device_info():
    if torch.cuda.is_available():
        return {
            "device": "cuda",
            "gpu_name": torch.cuda.get_device_name(0),
            "cuda_version": torch.version.cuda,
            "device_count": torch.cuda.device_count(),
        }

    return {
        "device": "cpu",
        "gpu_name": None,
        "cuda_version": None,
        "device_count": 0,
    }


def get_model_status():
    return {
        **get_device_info(),
        "models_loaded": dict(MODEL_LOAD_STATE),
        "model_sources": dict(MODEL_SOURCE_STATE),
    }


def set_model_loaded(model_name: str, loaded: bool = True):
    if model_name in MODEL_LOAD_STATE:
        MODEL_LOAD_STATE[model_name] = loaded


def set_model_source(model_name: str, source_path: str | None):
    key = f"{model_name}_checkpoint"
    if key in MODEL_SOURCE_STATE:
        MODEL_SOURCE_STATE[key] = os.path.abspath(source_path) if source_path else None
