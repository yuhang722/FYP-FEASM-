import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split, cross_val_score
from sklearn.metrics import classification_report, confusion_matrix, accuracy_score
from sklearn.preprocessing import StandardScaler
import joblib
import os
from typing import Dict, List, Tuple, Optional, Union
import logging

logger = logging.getLogger(__name__)

EMOTION_FEATURE_LABELS = ['Angry', 'Disgust', 'Fear', 'Happy', 'Sad', 'Surprise', 'Neutral']
RAW_AU_FEATURE_LABELS = [f'AU{i}' for i in range(1, 42)]
UBFC_AU_FEATURE_LABELS = [f'AU{i:02d}' for i in range(1, 42)]
AGGREGATIONS = ['mean', 'max', 'std']
LABEL_MAP = {
    'Low': 0,
    'Medium': 1,
    'Moderate': 1,
    'High': 2,
}
INVERSE_LABEL_MAP = {
    0: 'Low',
    1: 'Moderate',
    2: 'High',
}


def get_raw_feature_names() -> List[str]:
    return EMOTION_FEATURE_LABELS + RAW_AU_FEATURE_LABELS


def get_ubfc_aggregated_feature_names() -> List[str]:
    features = []
    for emotion_name in EMOTION_FEATURE_LABELS:
        for agg in AGGREGATIONS:
            features.append(f'{emotion_name}_{agg}')
    for au_name in UBFC_AU_FEATURE_LABELS:
        for agg in AGGREGATIONS:
            features.append(f'{au_name}_{agg}')
    return features


def convert_stress_labels(labels: Union[List, np.ndarray, pd.Series]) -> np.ndarray:
    labels = np.asarray(labels)
    if labels.dtype.kind in {'U', 'S', 'O'}:
        converted = []
        for label in labels:
            label_text = str(label).strip()
            if label_text not in LABEL_MAP:
                raise ValueError(f"Unknown stress label '{label_text}'. Expected one of {list(LABEL_MAP.keys())}.")
            converted.append(LABEL_MAP[label_text])
        return np.asarray(converted, dtype=int)
    return labels.astype(int)


class StressFeatureClassifier:
    """
    Classifier for stress analysis using emotion and AU features.

    Supports both:
      - 48 raw features: 7 emotion probs + 41 AU probs
      - 144 aggregated features: mean/max/std per feature
    """

    def __init__(
        self,
        model_type: str = 'random_forest',
        feature_names: Optional[List[str]] = None,
        label_map: Optional[Dict[str, int]] = None,
        **model_kwargs
    ):
        """
        Initialize the classifier.

        Args:
            model_type: Type of classifier ('random_forest', 'svm', 'xgboost')
            **model_kwargs: Additional parameters for the classifier
        """
        self.model_type = model_type
        self.model = None
        self.scaler = StandardScaler()
        self.feature_names = list(feature_names) if feature_names else get_raw_feature_names()
        self.label_map = dict(label_map or LABEL_MAP)
        self.inverse_label_map = {value: key for key, value in self.label_map.items() if key != 'Medium'}
        self.inverse_label_map.update(INVERSE_LABEL_MAP)
        self.is_trained = False

        # Initialize model based on type
        if model_type == 'random_forest':
            default_params = {
                'n_estimators': 100,
                'max_depth': None,
                'min_samples_split': 2,
                'min_samples_leaf': 1,
                'random_state': 42
            }
            default_params.update(model_kwargs)
            self.model = RandomForestClassifier(**default_params)
        elif model_type == 'svm':
            from sklearn.svm import SVC
            default_params = {
                'kernel': 'rbf',
                'C': 1.0,
                'gamma': 'scale',
                'random_state': 42,
                'probability': True,
            }
            default_params.update(model_kwargs)
            self.model = SVC(**default_params)
        elif model_type == 'xgboost':
            try:
                from xgboost import XGBClassifier
                default_params = {
                    'n_estimators': 100,
                    'max_depth': 6,
                    'learning_rate': 0.1,
                    'random_state': 42
                }
                default_params.update(model_kwargs)
                self.model = XGBClassifier(**default_params)
            except ImportError:
                logger.warning("XGBoost not installed, falling back to RandomForest")
                self.model_type = 'random_forest'
                self.model = RandomForestClassifier(n_estimators=100, random_state=42)
        else:
            raise ValueError(f"Unsupported model type: {model_type}")

    def _get_feature_names(self) -> List[str]:
        """Get the names of all 48 raw features."""
        return get_raw_feature_names()

    def _get_aggregated_feature_names(self) -> List[str]:
        """Get the names of all 144 aggregated features."""
        return get_ubfc_aggregated_feature_names()

    def extract_features_from_analysis(self, analysis_result) -> np.ndarray:
        """
        Extract features from the stress analyzer result.

        Args:
            analysis_result: Result from analyze_image() function

        Returns:
            numpy array of 48 features
        """
        emotion_probs = np.array(analysis_result.emotion_features['probabilities'])
        au_probs = np.array(analysis_result.au_features['probabilities'])

        # Ensure correct dimensions
        if len(emotion_probs) != 7:
            raise ValueError(f"Expected 7 emotion features, got {len(emotion_probs)}")
        if len(au_probs) != 41:
            raise ValueError(f"Expected 41 AU features, got {len(au_probs)}")

        features = np.concatenate([emotion_probs, au_probs])
        return features.reshape(1, -1)  # Return as row vector

    def prepare_dataframe(
        self,
        df: pd.DataFrame,
        label_column: str = 'label',
        feature_columns: Optional[List[str]] = None,
    ) -> Tuple[np.ndarray, np.ndarray, List[str]]:
        """
        Prepare an extracted-feature dataframe for training.

        The UBFC extracted CSV contains 144 feature columns:
        7 emotion features and 41 AU features, each aggregated as mean/max/std.
        This method validates and preserves that exact column order.
        """
        selected_feature_columns = list(feature_columns or get_ubfc_aggregated_feature_names())
        missing_columns = [column for column in selected_feature_columns + [label_column] if column not in df.columns]
        if missing_columns:
            raise ValueError(f"Missing required columns: {missing_columns}")

        X = df[selected_feature_columns].astype(float).values
        y = convert_stress_labels(df[label_column].values)
        return X, y, selected_feature_columns

    def prepare_dataset(self, features_list: List[np.ndarray],
                       labels: List[Union[str, int]]) -> Tuple[np.ndarray, np.ndarray]:
        """
        Prepare dataset for training.

        Args:
            features_list: List of feature arrays (each should be 48 or 144 features)
            labels: List of corresponding labels

        Returns:
            X, y as numpy arrays
        """
        if len(features_list) != len(labels):
            raise ValueError("Features and labels must have the same length")

        X = np.vstack(features_list)
        y = convert_stress_labels(labels)

        if X.shape[1] not in (48, 144):
            raise ValueError(f"Expected 48 or 144 features per sample, got {X.shape[1]}")

        return X, y

    def train(self, X: np.ndarray, y: np.ndarray,
              feature_names: Optional[List[str]] = None,
              validation_split: float = 0.2,
              cross_validate: bool = True) -> Dict:
        """
        Train the classifier.

        Args:
            X: Feature matrix (n_samples, 48 or 144)
            y: Target labels
            validation_split: Fraction of data to use for validation
            cross_validate: Whether to perform cross-validation

        Returns:
            Training results dictionary
        """
        if feature_names is not None:
            if len(feature_names) != X.shape[1]:
                raise ValueError(f"Feature name count {len(feature_names)} does not match X width {X.shape[1]}")
            self.feature_names = list(feature_names)
        elif X.shape[1] == 48:
            self.feature_names = self._get_feature_names()
        elif X.shape[1] == 144:
            self.feature_names = self._get_aggregated_feature_names()
        else:
            raise ValueError(f"Expected 48 or 144 features, got {X.shape[1]}")

        # Split data
        y = convert_stress_labels(y)

        X_train, X_val, y_train, y_val = train_test_split(
            X, y, test_size=validation_split, random_state=42, stratify=y
        )

        # Scale features
        X_train_scaled = self.scaler.fit_transform(X_train)
        X_val_scaled = self.scaler.transform(X_val)

        # Train model
        self.model.fit(X_train_scaled, y_train)
        self.is_trained = True

        # Evaluate
        train_pred = self.model.predict(X_train_scaled)
        val_pred = self.model.predict(X_val_scaled)

        results = {
            'train_accuracy': accuracy_score(y_train, train_pred),
            'val_accuracy': accuracy_score(y_val, val_pred),
            'train_classification_report': classification_report(y_train, train_pred, output_dict=True),
            'val_classification_report': classification_report(y_val, val_pred, output_dict=True),
            'feature_importance': self._get_feature_importance()
        }

        if cross_validate:
            cv_scores = cross_val_score(self.model, X_train_scaled, y_train, cv=5)
            results['cv_scores'] = cv_scores
            results['cv_mean'] = cv_scores.mean()
            results['cv_std'] = cv_scores.std()

        logger.info(f"Training completed. Validation accuracy: {results['val_accuracy']:.4f}")
        return results

    def _coerce_feature_matrix(self, X: Union[np.ndarray, List, pd.DataFrame]) -> np.ndarray:
        if isinstance(X, pd.DataFrame):
            missing_columns = [column for column in self.feature_names if column not in X.columns]
            if missing_columns:
                raise ValueError(f"Input dataframe is missing trained feature columns: {missing_columns}")
            matrix = X[self.feature_names].astype(float).values
        else:
            matrix = np.array(X, dtype=float)
            if matrix.ndim == 1:
                matrix = matrix.reshape(1, -1)

        expected_feature_count = len(self.feature_names)
        if matrix.shape[1] != expected_feature_count:
            raise ValueError(
                f"Expected {expected_feature_count} features based on trained schema, got {matrix.shape[1]}"
            )
        return matrix

    def predict(self, X: Union[np.ndarray, List]) -> np.ndarray:
        """
        Make predictions on new data.

        Args:
            X: Feature matrix or single feature vector

        Returns:
            Predicted labels
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")

        X = self._coerce_feature_matrix(X)
        X_scaled = self.scaler.transform(X)
        return self.model.predict(X_scaled)

    def predict_labels(self, X: Union[np.ndarray, List, pd.DataFrame]) -> List[str]:
        return [self.inverse_label_map.get(int(label), str(label)) for label in self.predict(X)]

    def predict_proba(self, X: Union[np.ndarray, List]) -> np.ndarray:
        """
        Get prediction probabilities.

        Args:
            X: Feature matrix or single feature vector

        Returns:
            Prediction probabilities
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before making predictions")

        X = self._coerce_feature_matrix(X)
        X_scaled = self.scaler.transform(X)

        if hasattr(self.model, 'predict_proba'):
            return self.model.predict_proba(X_scaled)
        else:
            # For models without predict_proba (like SVM with non-probabilistic kernels)
            decisions = self.model.decision_function(X_scaled)
            # Convert to probabilities using sigmoid
            probs = 1 / (1 + np.exp(-decisions))
            return np.column_stack([1 - probs, probs])

    def evaluate(self, X: np.ndarray, y: np.ndarray) -> Dict:
        """
        Evaluate model performance.

        Args:
            X: Feature matrix
            y: True labels

        Returns:
            Evaluation metrics
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before evaluation")

        predictions = self.predict(X)

        return {
            'accuracy': accuracy_score(y, predictions),
            'classification_report': classification_report(y, predictions, output_dict=True),
            'confusion_matrix': confusion_matrix(y, predictions).tolist()
        }

    def _get_feature_importance(self) -> Optional[Dict[str, float]]:
        """Get feature importance if available."""
        if hasattr(self.model, 'feature_importances_'):
            importance_dict = dict(zip(self.feature_names, self.model.feature_importances_))
            return dict(sorted(importance_dict.items(), key=lambda x: x[1], reverse=True))
        return None

    def save_model(self, filepath: str):
        """
        Save the trained model and scaler.

        Args:
            filepath: Path to save the model (without extension)
        """
        if not self.is_trained:
            raise ValueError("Model must be trained before saving")

        model_data = {
            'model': self.model,
            'scaler': self.scaler,
            'model_type': self.model_type,
            'feature_names': self.feature_names,
            'label_map': self.label_map,
            'inverse_label_map': self.inverse_label_map,
            'is_trained': self.is_trained
        }

        joblib.dump(model_data, f"{filepath}.pkl")
        logger.info(f"Model saved to {filepath}.pkl")

    def load_model(self, filepath: str):
        """
        Load a trained model and scaler.

        Args:
            filepath: Path to the saved model (without extension)
        """
        model_data = joblib.load(f"{filepath}.pkl")

        self.model = model_data['model']
        self.scaler = model_data['scaler']
        self.model_type = model_data['model_type']
        self.feature_names = model_data.get('feature_names', get_raw_feature_names())
        self.label_map = model_data.get('label_map', LABEL_MAP)
        self.inverse_label_map = model_data.get('inverse_label_map', INVERSE_LABEL_MAP)
        self.is_trained = model_data['is_trained']

        logger.info(f"Model loaded from {filepath}.pkl")

    def get_feature_importance_plot_data(self) -> Optional[Dict]:
        """Get data for plotting feature importance."""
        importance = self._get_feature_importance()
        if importance is None:
            return None

        # Get top 20 features
        top_features = list(importance.items())[:20]

        return {
            'features': [f[0] for f in top_features],
            'importance': [f[1] for f in top_features]
        }


# Convenience functions for common use cases
def create_stress_classifier(model_type: str = 'random_forest', **kwargs) -> StressFeatureClassifier:
    """Create a stress classifier with default parameters."""
    return StressFeatureClassifier(model_type=model_type, **kwargs)


def load_stress_classifier(filepath: str) -> StressFeatureClassifier:
    """Load a saved stress classifier."""
    classifier = StressFeatureClassifier()
    classifier.load_model(filepath)
    return classifier
