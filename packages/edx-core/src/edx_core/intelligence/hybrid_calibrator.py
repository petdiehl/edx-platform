"""Leakage-aware residual calibration for physics-based predictions."""

from dataclasses import dataclass
from typing import Sequence

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestRegressor
from sklearn.model_selection import GroupKFold


@dataclass(frozen=True)
class CalibrationPrediction:
    """Physics-plus-residual result and any out-of-distribution fallback warning."""

    value: float
    fallback_to_physics: bool
    warning: str | None = None


def _leakage_components(
    heat_ids: Sequence[str], furnace_ids: Sequence[str]
) -> np.ndarray:
    """Group rows connected by either heat or furnace identity."""
    if len(heat_ids) != len(furnace_ids):
        raise ValueError("heat_ids and furnace_ids must have equal lengths")
    parents = list(range(len(heat_ids)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(first: int, second: int) -> None:
        first_root = find(first)
        second_root = find(second)
        if first_root != second_root:
            parents[second_root] = first_root

    first_by_heat: dict[str, int] = {}
    first_by_furnace: dict[str, int] = {}
    for index, (heat_id, furnace_id) in enumerate(zip(heat_ids, furnace_ids)):
        if not heat_id or not furnace_id:
            raise ValueError("heat_ids and furnace_ids must be non-empty strings")
        if heat_id in first_by_heat:
            union(index, first_by_heat[heat_id])
        else:
            first_by_heat[heat_id] = index
        if furnace_id in first_by_furnace:
            union(index, first_by_furnace[furnace_id])
        else:
            first_by_furnace[furnace_id] = index
    roots: dict[int, int] = {}
    return np.asarray(
        [roots.setdefault(find(index), len(roots)) for index in range(len(parents))]
    )


class HybridResidualCalibrator:
    """Learn only experimental-minus-physics residuals without grouped leakage."""

    def __init__(
        self,
        *,
        n_splits: int = 5,
        random_state: int = 0,
        contamination: str | float = "auto",
    ) -> None:
        if n_splits < 2:
            raise ValueError("n_splits must be at least 2")
        self.n_splits = n_splits
        self.random_state = random_state
        self.contamination = contamination
        self._residual_model: RandomForestRegressor | None = None
        self._anomaly_detector: IsolationForest | None = None
        self.cv_splits: tuple[dict[str, tuple[str, ...]], ...] = ()
        self.cv_rmse: float | None = None

    def fit(
        self,
        features: Sequence[Sequence[float]],
        experimental_values: Sequence[float],
        physics_values: Sequence[float],
        *,
        heat_ids: Sequence[str],
        furnace_ids: Sequence[str],
    ) -> "HybridResidualCalibrator":
        """Fit residual ML after GroupKFold validation on connected heat/furnace groups."""
        feature_matrix = np.asarray(features, dtype=float)
        experimental = np.asarray(experimental_values, dtype=float)
        physical = np.asarray(physics_values, dtype=float)
        if feature_matrix.ndim != 2 or feature_matrix.shape[0] < 3:
            raise ValueError("features must be a 2D array with at least three rows")
        if not np.all(np.isfinite(feature_matrix)):
            raise ValueError("features must contain only finite values")
        row_count = feature_matrix.shape[0]
        if (
            experimental.shape != (row_count,)
            or physical.shape != (row_count,)
            or not np.all(np.isfinite(experimental))
            or not np.all(np.isfinite(physical))
        ):
            raise ValueError("Experimental and physics values must be finite row vectors")
        if len(heat_ids) != len(furnace_ids):
            raise ValueError("heat_ids and furnace_ids must have equal lengths")
        if len(heat_ids) != row_count:
            raise ValueError("Each row requires one heat_id and one furnace_id")

        groups = _leakage_components(heat_ids, furnace_ids)
        group_count = int(np.unique(groups).size)
        if group_count < 2:
            raise ValueError("At least two independent heat/furnace groups are required")
        split_count = min(self.n_splits, group_count)
        residuals = experimental - physical
        out_of_fold = np.empty(row_count, dtype=float)
        fold_details: list[dict[str, tuple[str, ...]]] = []
        splitter = GroupKFold(n_splits=split_count)
        for train_indices, validation_indices in splitter.split(
            feature_matrix, residuals, groups
        ):
            model = RandomForestRegressor(
                n_estimators=100,
                min_samples_leaf=1,
                random_state=self.random_state,
                n_jobs=1,
            )
            model.fit(feature_matrix[train_indices], residuals[train_indices])
            out_of_fold[validation_indices] = model.predict(
                feature_matrix[validation_indices]
            )
            fold_details.append(
                {
                    "train_heat_ids": tuple(
                        sorted({heat_ids[index] for index in train_indices})
                    ),
                    "validation_heat_ids": tuple(
                        sorted({heat_ids[index] for index in validation_indices})
                    ),
                    "train_furnace_ids": tuple(
                        sorted({furnace_ids[index] for index in train_indices})
                    ),
                    "validation_furnace_ids": tuple(
                        sorted({furnace_ids[index] for index in validation_indices})
                    ),
                }
            )

        self.cv_splits = tuple(fold_details)
        self.cv_rmse = float(np.sqrt(np.mean((out_of_fold - residuals) ** 2)))
        self._residual_model = RandomForestRegressor(
            n_estimators=100,
            min_samples_leaf=1,
            random_state=self.random_state,
            n_jobs=1,
        )
        self._residual_model.fit(feature_matrix, residuals)
        self._anomaly_detector = IsolationForest(
            contamination=self.contamination,
            random_state=self.random_state,
        )
        self._anomaly_detector.fit(feature_matrix)
        return self

    def predict(
        self, features: Sequence[float], physics_prediction: float
    ) -> CalibrationPrediction:
        """Apply the residual only for in-distribution inputs; otherwise use physics."""
        if self._residual_model is None or self._anomaly_detector is None:
            raise RuntimeError("HybridResidualCalibrator must be fitted before predict")
        feature_vector = np.asarray(features, dtype=float)
        if feature_vector.ndim != 1 or not np.all(np.isfinite(feature_vector)):
            raise ValueError("features must be a finite one-dimensional vector")
        if not np.isfinite(physics_prediction):
            raise ValueError("physics_prediction must be finite")
        feature_row = feature_vector.reshape(1, -1)
        if feature_row.shape[1] != self._residual_model.n_features_in_:
            raise ValueError("features have a different size than the calibrated inputs")
        if self._anomaly_detector.predict(feature_row)[0] < 0:
            return CalibrationPrediction(
                value=float(physics_prediction),
                fallback_to_physics=True,
                warning=(
                    "ML residual correction disabled for an out-of-distribution "
                    "input; fallback_to_physics=True."
                ),
            )
        residual = float(self._residual_model.predict(feature_row)[0])
        return CalibrationPrediction(
            value=float(physics_prediction + residual),
            fallback_to_physics=False,
        )
