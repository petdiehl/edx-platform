"""Residual learning uses heat/furnace grouped folds and anomaly fallback."""

import numpy as np
import pytest

from edx_core.intelligence.hybrid_calibrator import HybridResidualCalibrator


def test_group_kfold_excludes_shared_heats_and_furnaces_from_other_folds() -> None:
    features = np.arange(10, dtype=float).reshape(-1, 1)
    physical = np.linspace(10.0, 19.0, 10)
    experimental = physical + np.linspace(-0.2, 0.2, 10)
    heat_ids = [
        "heat-a",
        "heat-a",
        "heat-b",
        "heat-c",
        "heat-d",
        "heat-e",
        "heat-f",
        "heat-g",
        "heat-h",
        "heat-i",
    ]
    furnace_ids = [
        "furnace-a",
        "furnace-b",
        "furnace-c",
        "furnace-c",
        "furnace-d",
        "furnace-e",
        "furnace-f",
        "furnace-g",
        "furnace-h",
        "furnace-i",
    ]
    calibrator = HybridResidualCalibrator(n_splits=4).fit(
        features,
        experimental,
        physical,
        heat_ids=heat_ids,
        furnace_ids=furnace_ids,
    )

    assert calibrator.cv_rmse is not None
    for fold in calibrator.cv_splits:
        assert not set(fold["train_heat_ids"]) & set(fold["validation_heat_ids"])
        assert not set(fold["train_furnace_ids"]) & set(
            fold["validation_furnace_ids"]
        )


def test_hybrid_model_adds_only_learned_residual() -> None:
    features = np.arange(8, dtype=float).reshape(-1, 1)
    physical = np.full(8, 100.0)
    residual = np.full(8, 5.0)
    calibrator = HybridResidualCalibrator(random_state=7).fit(
        features,
        physical + residual,
        physical,
        heat_ids=[f"h-{index}" for index in range(8)],
        furnace_ids=[f"f-{index}" for index in range(8)],
    )

    prediction = calibrator.predict([3.0], 100.0)

    assert prediction.value == pytest.approx(105.0)
    assert not prediction.fallback_to_physics
    assert prediction.warning is None


def test_outlier_uses_physical_prediction_without_ml_residual() -> None:
    features = np.arange(8, dtype=float).reshape(-1, 1)
    physical = np.full(8, 100.0)
    calibrator = HybridResidualCalibrator(random_state=1).fit(
        features,
        physical + 5.0,
        physical,
        heat_ids=[f"h-{index}" for index in range(8)],
        furnace_ids=[f"f-{index}" for index in range(8)],
    )

    prediction = calibrator.predict([1_000_000.0], 100.0)

    assert prediction.value == 100.0
    assert prediction.fallback_to_physics
    assert prediction.warning and "fallback_to_physics=True" in prediction.warning


@pytest.mark.parametrize(
    "values",
    [
        {"features": [[1.0], [2.0]], "heat_ids": ["h1", "h2"], "furnace_ids": ["f1", "f2"]},
        {"features": [[1.0], [2.0], [3.0]], "heat_ids": ["h1", "h2", "h3"], "furnace_ids": ["f1", "f2"]},
    ],
)
def test_fit_rejects_too_few_rows_or_mismatched_groups(values: dict) -> None:
    with pytest.raises(ValueError):
        HybridResidualCalibrator().fit(
            values["features"],
            [1.0] * len(values["features"]),
            [0.0] * len(values["features"]),
            heat_ids=values["heat_ids"],
            furnace_ids=values["furnace_ids"],
        )


def test_fit_rejects_fully_connected_group_graph() -> None:
    features = [[0.0], [1.0], [2.0]]
    with pytest.raises(ValueError, match="independent"):
        HybridResidualCalibrator().fit(
            features,
            [1.0, 2.0, 3.0],
            [0.0, 1.0, 2.0],
            heat_ids=["h1", "h2", "h3"],
            furnace_ids=["f1", "f1", "f1"],
        )


def test_predict_requires_fit_and_valid_feature_shape() -> None:
    with pytest.raises(RuntimeError, match="fitted"):
        HybridResidualCalibrator().predict([1.0], 2.0)

    features = np.arange(4, dtype=float).reshape(-1, 1)
    calibrator = HybridResidualCalibrator().fit(
        features,
        [1.0, 2.0, 3.0, 4.0],
        [0.0, 1.0, 2.0, 3.0],
        heat_ids=["h1", "h2", "h3", "h4"],
        furnace_ids=["f1", "f2", "f3", "f4"],
    )
    with pytest.raises(ValueError, match="different size"):
        calibrator.predict([1.0, 2.0], 1.0)
    with pytest.raises(ValueError, match="finite one-dimensional"):
        calibrator.predict([[1.0]], 1.0)
    with pytest.raises(ValueError, match="physics_prediction"):
        calibrator.predict([1.0], float("inf"))


def test_calibrator_rejects_bad_group_and_training_inputs() -> None:
    with pytest.raises(ValueError, match="n_splits"):
        HybridResidualCalibrator(n_splits=1)
    with pytest.raises(ValueError, match="equal lengths"):
        HybridResidualCalibrator().fit(
            [[0.0], [1.0], [2.0]],
            [1.0, 2.0, 3.0],
            [0.0, 1.0, 2.0],
            heat_ids=["h1", "h2", "h3"],
            furnace_ids=["f1"],
        )
    with pytest.raises(ValueError, match="non-empty"):
        HybridResidualCalibrator().fit(
            [[0.0], [1.0], [2.0]],
            [1.0, 2.0, 3.0],
            [0.0, 1.0, 2.0],
            heat_ids=["h1", "", "h3"],
            furnace_ids=["f1", "f2", "f3"],
        )
    with pytest.raises(ValueError, match="finite"):
        HybridResidualCalibrator().fit(
            [[0.0], [float("nan")], [2.0]],
            [1.0, 2.0, 3.0],
            [0.0, 1.0, 2.0],
            heat_ids=["h1", "h2", "h3"],
            furnace_ids=["f1", "f2", "f3"],
        )
