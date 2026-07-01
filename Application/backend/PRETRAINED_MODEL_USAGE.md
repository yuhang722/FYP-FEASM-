# Pretrained Swin-FER Weight

Place the upstream pretrained checkpoint at:

`backend/pretrained_models/swin_fer_pretrained.pt`

Or set a custom path with the environment variable:

`SWIN_FER_CHECKPOINT_PATH`

Examples:

```powershell
$env:SWIN_FER_CHECKPOINT_PATH = "C:\path\to\swin_fer_pretrained.pt"
python scripts\resolve_swin_checkpoint.py
python scripts\evaluate_swin_checkpoint.py --checkpoint $env:SWIN_FER_CHECKPOINT_PATH --data-dir C:\path\to\FER2013_processed\val
```

If the explicit pretrained checkpoint is missing or unusable, the backend falls back to the legacy local checkpoints.
