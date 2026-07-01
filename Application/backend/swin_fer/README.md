# Swin-FER Extraction

This package isolates the Swin Transformer portion of the upstream repository:

- Source repo: `mujiyantosvc/Facial-Expression-Recognition-FER-for-Mental-Health-Detection-`
- Extracted from:
  - `utilities/train_model.py`
  - `utilities/preprocess_data.py`

## What Changed

- Moved the upstream `CustomSwinTransformer` into `models/swin_fer.py`
- Kept the same Swin backbone family:
  - `timm.create_model("swin_base_patch4_window7_224", ...)`
- Refactored the model into reusable production-style code:
  - configurable `num_classes`
  - configurable `dropout`
  - optional pretrained backbone
  - optional checkpoint loading
  - `predict()` helper for inference
- Split training logic into `training/train_swin_fer.py`
- Split preprocessing into reusable `data/preprocess_fer2013.py`
- Added `integration/swin_fer_infer.py` for direct inference use

## Fixes Applied

- Fixed missing `tqdm` import usage from the upstream training script
- Fixed the broken upstream requirement `tim==0.9.2` to `timm`
- Removed hardcoded CUDA-only training assumptions
- Added validation loop and checkpoint saving
- Added proper CLI argument parsing and logging
- Added grayscale-to-RGB conversion so FER2013 images work with Swin

## Folder Structure

```text
swin_fer/
  models/
    swin_fer.py
  data/
    preprocess_fer2013.py
  training/
    train_swin_fer.py
  integration/
    swin_fer_infer.py
  requirements-swin-fer.txt
  README.md
```

## How To Preprocess FER2013

```bash
python -m swin_fer.data.preprocess_fer2013 \
  --input-csv path/to/fer2013.csv \
  --output-dir path/to/FER2013_processed
```

Expected output:

```text
FER2013_processed/
  train/
  val/
  test/
```

## How To Train

```bash
python -m swin_fer.training.train_swin_fer \
  --data-dir path/to/FER2013_processed \
  --epochs 10 \
  --batch-size 32 \
  --pretrained \
  --output-dir checkpoints
```

## How To Run Inference

```python
from swin_fer.integration.swin_fer_infer import SwinFERInference

infer = SwinFERInference("checkpoints/swin_fer_best.pt")
result = infer.predict("face.jpg")
print(result["predicted_label"], result["probabilities"])
```
