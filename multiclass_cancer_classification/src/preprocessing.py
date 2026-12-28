"""Training-only feature selection and standardization."""

from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.decomposition import PCA
from sklearn.preprocessing import StandardScaler
from sklearn.utils.validation import check_is_fitted


class FeaturePreprocessor(TransformerMixin, BaseEstimator):
    def __init__(self, n_features: int = 1000):
        self.n_features = n_features

    @staticmethod
    def _validate_features(features: pd.DataFrame) -> None:
        if not isinstance(features, pd.DataFrame):
            raise ValueError("Features must be a pandas DataFrame")
        if features.columns.has_duplicates or any(
            not isinstance(name, str) or not name.strip() for name in features.columns
        ):
            raise ValueError("Feature columns must have unique, nonempty names")
        if "Class" in features.columns:
            raise ValueError("Class labels cannot be input features")
        if any(not pd.api.types.is_numeric_dtype(dtype) for dtype in features.dtypes):
            raise ValueError("Features must be numeric")
        if not np.isfinite(features.to_numpy(dtype=np.float64)).all():
            raise ValueError("Features must be finite")

    def fit(self, features: pd.DataFrame, y=None):
        self._validate_features(features)
        if not isinstance(self.n_features, int) or not 1 <= self.n_features <= features.shape[1]:
            raise ValueError("n_features must be between 1 and the input column count")
        if features.empty:
            raise ValueError("Training features must contain samples")

        variances = features.var(axis=0, ddof=0).to_numpy()
        if not np.isfinite(variances).all():
            raise ValueError("Feature variances must be finite")
        selected_indices = np.argsort(-variances, kind="stable")[: self.n_features]
        selected_columns = features.columns[selected_indices].tolist()
        scaler = StandardScaler().fit(features.loc[:, selected_columns])

        self.input_columns_ = features.columns.tolist()
        self.selected_indices_ = selected_indices
        self.selected_columns_ = selected_columns
        self.scaler_ = scaler
        return self

    def transform(self, features: pd.DataFrame) -> pd.DataFrame:
        check_is_fitted(self, ["input_columns_", "selected_columns_", "scaler_"])
        if not isinstance(features, pd.DataFrame):
            raise ValueError("Features must be a pandas DataFrame")
        if features.columns.tolist() != self.input_columns_:
            raise ValueError("Input feature columns are missing, extra, or reordered")
        self._validate_features(features)
        transformed = self.scaler_.transform(features.loc[:, self.selected_columns_])
        if not np.isfinite(transformed).all():
            raise ValueError("Transformed features must be finite")
        return pd.DataFrame(
            transformed, index=features.index, columns=self.selected_columns_
        )

    def save(self, path: Path) -> None:
        check_is_fitted(self, ["input_columns_", "selected_columns_", "scaler_"])
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: Path) -> "FeaturePreprocessor":
        bundle = joblib.load(path)
        if not isinstance(bundle, cls):
            raise ValueError("Saved bundle is not a FeaturePreprocessor")
        check_is_fitted(bundle, ["input_columns_", "selected_columns_", "scaler_"])
        return bundle


class PCAReducer(TransformerMixin, BaseEstimator):
    def __init__(self, n_components: int = 50):
        self.n_components = n_components

    def fit(self, features: pd.DataFrame, y=None):
        FeaturePreprocessor._validate_features(features)
        if (
            not isinstance(self.n_components, int)
            or isinstance(self.n_components, bool)
            or not 1 <= self.n_components <= min(features.shape)
        ):
            raise ValueError("n_components must be between 1 and the smaller input dimension")
        self.pca_ = PCA(
            n_components=self.n_components, svd_solver="full", random_state=42
        ).fit(features)
        self.input_columns_ = features.columns.tolist()
        return self

    def transform(self, features: pd.DataFrame) -> pd.DataFrame:
        check_is_fitted(self, ["input_columns_", "pca_"])
        if not isinstance(features, pd.DataFrame):
            raise ValueError("Features must be a pandas DataFrame")
        if features.columns.tolist() != self.input_columns_:
            raise ValueError("Input feature columns are missing, extra, or reordered")
        FeaturePreprocessor._validate_features(features)
        transformed = self.pca_.transform(features)
        if not np.isfinite(transformed).all():
            raise ValueError("Transformed features must be finite")
        return pd.DataFrame(
            transformed,
            index=features.index,
            columns=[f"pc_{number}" for number in range(self.n_components)],
        )

    def save(self, path: Path) -> None:
        check_is_fitted(self, ["input_columns_", "pca_"])
        joblib.dump(self, path)

    @classmethod
    def load(cls, path: Path) -> "PCAReducer":
        bundle = joblib.load(path)
        if not isinstance(bundle, cls):
            raise ValueError("Saved bundle is not a PCAReducer")
        check_is_fitted(bundle, ["input_columns_", "pca_"])
        return bundle
