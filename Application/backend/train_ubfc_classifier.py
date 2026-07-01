"""
Clean, split, train, and evaluate UBFC-Phys stress classifiers.

UBFC-Phys labels in this project are task-condition-based labels, not
clinical diagnosis labels:
- T1 is treated as Low because it is the rest baseline.
- T2/T3 with ctrl are treated as Medium because they are stress tasks under
  an easier/control condition.
- T2/T3 with test are treated as High because they are stress tasks under a
  harder/test condition.

The classifier must learn from extracted facial FER/AU features only. It must
not learn from task, scenario, subject_id, or timing metadata, because task and
scenario were used to create the labels and would cause label leakage.
"""

import argparse
import json
from pathlib import Path
from typing import Dict, List, Tuple

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
)
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from app.services.stress_classifier import get_ubfc_aggregated_feature_names


LABEL_ORDER = ["Low", "Medium", "High"]
LABEL_TO_ID = {"Low": 0, "Medium": 1, "High": 2}
ID_TO_LABEL = {value: key for key, value in LABEL_TO_ID.items()}
LEAKAGE_COLUMNS = {
    "subject_id",
    "video_path",
    "task",
    "scenario",
    "label",
    "clip_start_sec",
    "clip_end_sec",
    "clip_duration",
    "valid_frame_count",
}


def print_label_distribution(df: pd.DataFrame, title: str) -> None:
    print(f"\n{title}")
    counts = df["label"].value_counts().reindex(LABEL_ORDER, fill_value=0)
    for label, count in counts.items():
        percent = (count / len(df) * 100.0) if len(df) else 0.0
        print(f"  {label}: {count} ({percent:.1f}%)")


def load_and_clean_csv(input_csv: Path) -> pd.DataFrame:
    df = pd.read_csv(input_csv).copy()
    original_count = len(df)

    required_columns = LEAKAGE_COLUMNS - {"clip_duration"}
    missing_required = sorted(required_columns - set(df.columns))
    if missing_required:
        raise ValueError(f"Missing required columns: {missing_required}")

    print(f"Original row count: {original_count}")
    print_label_distribution(df, "Label distribution before cleaning:")

    df["clip_duration"] = df["clip_end_sec"] - df["clip_start_sec"]
    cleaned_df = df[
        (df["clip_duration"] >= 8)
        & (df["valid_frame_count"] >= 5)
    ].copy()

    print(f"\nCleaned row count: {len(cleaned_df)}")
    print(f"Removed rows: {original_count - len(cleaned_df)}")
    print_label_distribution(cleaned_df, "Label distribution after cleaning:")

    return cleaned_df.reset_index(drop=True)


def get_feature_columns(df: pd.DataFrame) -> List[str]:
    expected_features = get_ubfc_aggregated_feature_names()
    missing_features = [column for column in expected_features if column not in df.columns]
    if missing_features:
        raise ValueError(f"Missing FER/AU feature columns: {missing_features}")

    feature_columns = [column for column in expected_features if column in df.columns]
    leakage_in_features = sorted(set(feature_columns) & LEAKAGE_COLUMNS)
    if leakage_in_features:
        raise ValueError(f"Leakage columns found in X: {leakage_in_features}")

    for column in ["task", "scenario", "subject_id", "label"]:
        assert column not in feature_columns, f"Leakage check failed: {column} is in X columns"

    non_numeric = [
        column for column in feature_columns
        if not pd.api.types.is_numeric_dtype(df[column])
    ]
    if non_numeric:
        raise ValueError(f"Non-numeric feature columns found: {non_numeric}")

    return feature_columns


def clean_feature_values(df: pd.DataFrame, feature_columns: List[str]) -> pd.DataFrame:
    cleaned_df = df.copy()
    cleaned_df[feature_columns] = cleaned_df[feature_columns].replace([np.inf, -np.inf], np.nan)
    nan_count = int(cleaned_df[feature_columns].isna().sum().sum())

    if nan_count:
        print(f"\nFound {nan_count} NaN/inf feature values. Applying median imputation.")
        medians = cleaned_df[feature_columns].median(numeric_only=True)
        cleaned_df[feature_columns] = cleaned_df[feature_columns].fillna(medians)

    remaining_nan_count = int(cleaned_df[feature_columns].isna().sum().sum())
    if remaining_nan_count:
        raise ValueError(f"Feature cleaning failed. Remaining NaN values: {remaining_nan_count}")

    print(f"\nFinal feature column count: {len(feature_columns)}")
    print(f"Metadata columns excluded from X: {sorted(LEAKAGE_COLUMNS)}")

    return cleaned_df


def subject_group_split(
    df: pd.DataFrame,
    train_size: float,
    val_size: float,
    random_state: int,
) -> Tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    groups = df["subject_id"]
    train_splitter = GroupShuffleSplit(
        n_splits=1,
        train_size=train_size,
        random_state=random_state,
    )
    train_idx, temp_idx = next(train_splitter.split(df, df["label"], groups=groups))
    train_df = df.iloc[train_idx].copy()
    temp_df = df.iloc[temp_idx].copy()

    relative_val_size = val_size / (1.0 - train_size)
    val_splitter = GroupShuffleSplit(
        n_splits=1,
        train_size=relative_val_size,
        random_state=random_state,
    )
    val_idx, test_idx = next(
        val_splitter.split(temp_df, temp_df["label"], groups=temp_df["subject_id"])
    )
    val_df = temp_df.iloc[val_idx].copy()
    test_df = temp_df.iloc[test_idx].copy()

    train_subjects = set(train_df["subject_id"].astype(str))
    val_subjects = set(val_df["subject_id"].astype(str))
    test_subjects = set(test_df["subject_id"].astype(str))

    assert not (train_subjects & val_subjects), "Subject overlap between train and validation"
    assert not (train_subjects & test_subjects), "Subject overlap between train and test"
    assert not (val_subjects & test_subjects), "Subject overlap between validation and test"

    print("\nSubject-independent split:")
    print(f"  Train subjects: {len(train_subjects)}")
    print(f"  Val subjects: {len(val_subjects)}")
    print(f"  Test subjects: {len(test_subjects)}")
    print(f"  Train rows: {len(train_df)}")
    print(f"  Val rows: {len(val_df)}")
    print(f"  Test rows: {len(test_df)}")
    print("  Subject overlap check: passed")

    print_label_distribution(train_df, "Train label distribution:")
    print_label_distribution(val_df, "Validation label distribution:")
    print_label_distribution(test_df, "Test label distribution:")

    return (
        train_df.reset_index(drop=True),
        val_df.reset_index(drop=True),
        test_df.reset_index(drop=True),
    )


def encode_labels(labels: pd.Series) -> np.ndarray:
    unknown_labels = sorted(set(labels.astype(str)) - set(LABEL_TO_ID))
    if unknown_labels:
        raise ValueError(f"Unknown labels found: {unknown_labels}")
    return labels.map(LABEL_TO_ID).astype(int).to_numpy()


def build_models() -> Dict[str, object]:
    models = {
        "logistic_regression": Pipeline([
            ("scaler", StandardScaler()),
            (
                "model",
                LogisticRegression(
                    max_iter=2000,
                    class_weight="balanced",
                    random_state=42,
                ),
            ),
        ]),
        "random_forest": RandomForestClassifier(
            n_estimators=300,
            class_weight="balanced",
            random_state=42,
            n_jobs=1,
        ),
    }

    try:
        from xgboost import XGBClassifier

        models["xgboost"] = XGBClassifier(
            n_estimators=300,
            max_depth=4,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            objective="multi:softprob",
            eval_metric="mlogloss",
            random_state=42,
        )
    except ImportError:
        print("\nWarning: XGBoost is not installed. Skipping XGBoost model.")

    return models


def evaluate_model(model, X, y, split_name: str, model_name: str) -> Dict[str, object]:
    predictions = model.predict(X)
    report = classification_report(
        y,
        predictions,
        labels=[0, 1, 2],
        target_names=LABEL_ORDER,
        zero_division=0,
    )
    matrix = confusion_matrix(y, predictions, labels=[0, 1, 2])

    metrics = {
        "model": model_name,
        "split": split_name,
        "accuracy": accuracy_score(y, predictions),
        "macro_precision": precision_score(y, predictions, average="macro", zero_division=0),
        "macro_recall": recall_score(y, predictions, average="macro", zero_division=0),
        "macro_f1": f1_score(y, predictions, average="macro", zero_division=0),
        "weighted_f1": f1_score(y, predictions, average="weighted", zero_division=0),
        "classification_report": report,
        "confusion_matrix": matrix,
    }

    print(f"\n{model_name} - {split_name}")
    print(f"  Accuracy: {metrics['accuracy']:.4f}")
    print(f"  Macro precision: {metrics['macro_precision']:.4f}")
    print(f"  Macro recall: {metrics['macro_recall']:.4f}")
    print(f"  Macro F1: {metrics['macro_f1']:.4f}")
    print(f"  Weighted F1: {metrics['weighted_f1']:.4f}")
    print("\nClassification report:")
    print(report)
    print("Confusion matrix [Low, Medium, High]:")
    print(matrix)

    return metrics


def save_confusion_matrix_image(matrix: np.ndarray, labels: List[str], output_path: Path) -> None:
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("\nWarning: matplotlib is not installed. Skipping confusion matrix image.")
        return

    fig, ax = plt.subplots(figsize=(5, 4))
    image = ax.imshow(matrix, cmap="Blues")
    ax.set_xticks(range(len(labels)))
    ax.set_yticks(range(len(labels)))
    ax.set_xticklabels(labels)
    ax.set_yticklabels(labels)
    ax.set_xlabel("Predicted")
    ax.set_ylabel("Actual")
    ax.set_title("Best Model Confusion Matrix")

    threshold = matrix.max() / 2.0 if matrix.max() else 0.0
    for row in range(matrix.shape[0]):
        for col in range(matrix.shape[1]):
            color = "white" if matrix[row, col] > threshold else "black"
            ax.text(col, row, str(matrix[row, col]), ha="center", va="center", color=color)

    fig.colorbar(image, ax=ax)
    fig.tight_layout()
    fig.savefig(output_path, dpi=160)
    plt.close(fig)


def save_outputs(
    output_dir: Path,
    cleaned_df: pd.DataFrame,
    train_df: pd.DataFrame,
    val_df: pd.DataFrame,
    test_df: pd.DataFrame,
    feature_columns: List[str],
    best_model,
    best_model_name: str,
    evaluation_rows: List[Dict[str, object]],
    best_test_confusion_matrix: np.ndarray,
) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    cleaned_df.to_csv(output_dir / "ubfc_features_cleaned.csv", index=False)
    train_df.to_csv(output_dir / "train.csv", index=False)
    val_df.to_csv(output_dir / "val.csv", index=False)
    test_df.to_csv(output_dir / "test.csv", index=False)

    with open(output_dir / "feature_columns.json", "w", encoding="utf-8") as file:
        json.dump(feature_columns, file, indent=2)

    label_encoder_payload = {
        "label_to_id": LABEL_TO_ID,
        "id_to_label": ID_TO_LABEL,
        "label_order": LABEL_ORDER,
    }
    joblib.dump(label_encoder_payload, output_dir / "label_encoder.pkl")

    model_payload = {
        "model": best_model,
        "model_name": best_model_name,
        "feature_columns": feature_columns,
        "label_to_id": LABEL_TO_ID,
        "id_to_label": ID_TO_LABEL,
        "label_order": LABEL_ORDER,
        "label_type": "UBFC-Phys task-condition-based stress labels",
    }
    joblib.dump(model_payload, output_dir / "best_ubfc_stress_classifier.pkl")

    serializable_rows = []
    for row in evaluation_rows:
        clean_row = {
            key: value
            for key, value in row.items()
            if key not in {"classification_report", "confusion_matrix"}
        }
        clean_row["confusion_matrix"] = row["confusion_matrix"].tolist()
        serializable_rows.append(clean_row)
    pd.DataFrame(serializable_rows).to_csv(output_dir / "evaluation_results.csv", index=False)

    save_confusion_matrix_image(
        best_test_confusion_matrix,
        LABEL_ORDER,
        output_dir / "confusion_matrix.png",
    )

    print(f"\nSaved outputs to: {output_dir}")
    print("  ubfc_features_cleaned.csv")
    print("  train.csv")
    print("  val.csv")
    print("  test.csv")
    print("  best_ubfc_stress_classifier.pkl")
    print("  label_encoder.pkl")
    print("  feature_columns.json")
    print("  evaluation_results.csv")
    print("  confusion_matrix.png, if matplotlib is installed")


def run_training(input_csv: Path, output_dir: Path, random_state: int) -> None:
    cleaned_df = load_and_clean_csv(input_csv)
    feature_columns = get_feature_columns(cleaned_df)
    cleaned_df = clean_feature_values(cleaned_df, feature_columns)

    train_df, val_df, test_df = subject_group_split(
        cleaned_df,
        train_size=0.70,
        val_size=0.15,
        random_state=random_state,
    )

    for forbidden_column in ["task", "scenario", "subject_id", "label"]:
        assert forbidden_column not in feature_columns, (
            f"Leakage check failed: {forbidden_column} is in X columns"
        )

    train_subjects = set(train_df["subject_id"].astype(str))
    test_subjects = set(test_df["subject_id"].astype(str))
    assert not (train_subjects & test_subjects), "Train and test subjects overlap"

    output_dir.mkdir(parents=True, exist_ok=True)
    cleaned_df.to_csv(output_dir / "ubfc_features_cleaned.csv", index=False)
    train_df.to_csv(output_dir / "train.csv", index=False)
    val_df.to_csv(output_dir / "val.csv", index=False)
    test_df.to_csv(output_dir / "test.csv", index=False)

    X_train = train_df[feature_columns].to_numpy(dtype=float)
    y_train = encode_labels(train_df["label"])
    X_val = val_df[feature_columns].to_numpy(dtype=float)
    y_val = encode_labels(val_df["label"])
    X_test = test_df[feature_columns].to_numpy(dtype=float)
    y_test = encode_labels(test_df["label"])

    models = build_models()
    evaluation_rows = []
    best_model = None
    best_model_name = None
    best_val_macro_f1 = -1.0
    best_test_confusion_matrix = None

    for model_name, model in models.items():
        print(f"\nTraining {model_name}...")
        model.fit(X_train, y_train)

        val_metrics = evaluate_model(model, X_val, y_val, "validation", model_name)
        test_metrics = evaluate_model(model, X_test, y_test, "test", model_name)
        evaluation_rows.extend([val_metrics, test_metrics])

        if val_metrics["macro_f1"] > best_val_macro_f1:
            best_val_macro_f1 = val_metrics["macro_f1"]
            best_model = model
            best_model_name = model_name
            best_test_confusion_matrix = test_metrics["confusion_matrix"]

    print(f"\nBest model by validation macro-F1: {best_model_name} ({best_val_macro_f1:.4f})")

    save_outputs(
        output_dir=output_dir,
        cleaned_df=cleaned_df,
        train_df=train_df,
        val_df=val_df,
        test_df=test_df,
        feature_columns=feature_columns,
        best_model=best_model,
        best_model_name=best_model_name,
        evaluation_rows=evaluation_rows,
        best_test_confusion_matrix=best_test_confusion_matrix,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Train UBFC-Phys stress classifiers without metadata leakage.")
    parser.add_argument(
        "--input_csv",
        type=Path,
        default=Path("ubfc_features.csv"),
        help="Path to ubfc_features.csv",
    )
    parser.add_argument(
        "--output_dir",
        type=Path,
        default=Path("outputs"),
        help="Directory for cleaned data, splits, models, and evaluation files",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed for subject split")
    args = parser.parse_args()

    run_training(args.input_csv, args.output_dir, args.seed)


if __name__ == "__main__":
    main()
