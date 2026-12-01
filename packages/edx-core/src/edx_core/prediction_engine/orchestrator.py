"""Registry-driven scientific calculations with mandatory provenance receipts."""

from typing import Any
import math

import numpy as np

from edx_core.contracts.schemas import (
    CalculationReceipt,
    ChemicalComposition,
    HeatRecord,
)
from edx_core.physics_engine.diffusion import (
    MODEL_ID as DIFFUSION_MODEL_ID,
    REFERENCE as DIFFUSION_REFERENCE,
    arrhenius_diffusivity_m2_s,
)
from edx_core.physics_engine.heat_transfer import (
    MODEL_ID as HEAT_TRANSFER_MODEL_ID,
    REFERENCE as HEAT_TRANSFER_REFERENCE,
    solve_heat_transfer_1d,
)
from edx_core.physics_engine.martensite import (
    MODEL_ID as MARTENSITE_MODEL_ID,
    REFERENCE as MARTENSITE_REFERENCE,
    martensite_fraction,
)
from edx_core.physics_engine.tempering import (
    MODEL_ID as TEMPERING_MODEL_ID,
    REFERENCE as TEMPERING_REFERENCE,
    hollomon_jaffe_parameter,
)
from edx_core.scientific_lib.critical_temperatures import (
    MODEL_ID as CRITICAL_MODEL_ID,
    REFERENCE as CRITICAL_REFERENCE,
    critical_temperatures,
)
from edx_core.validation_center.guards import DomainValidator


class PredictionOrchestrator:
    """Dispatch a model calculation and package SI results with provenance."""

    def __init__(self, validator: DomainValidator | None = None) -> None:
        """Use a supplied validator or load the repository's canonical registry."""
        self.validator = validator or DomainValidator()

    def calculate(
        self,
        model_id: str,
        *,
        composition: ChemicalComposition | None = None,
        temperature_k: float | None = None,
        duration_s: float | None = None,
        martensite_start_k: float | None = None,
        available_austenite_fraction: float | None = None,
        celsius_constant: float | None = None,
        pre_exponential_m2_s: float | None = None,
        activation_energy_j_mol: float | None = None,
        initial_temperature_k: list[float] | None = None,
        density_kg_m3: float | None = None,
        specific_heat_j_kg_k: float | None = None,
        conductivity_w_m_k: float | None = None,
        dx_m: float | None = None,
        dt_s: float | None = None,
        steps: int | None = None,
        geometry: str | None = None,
        convection_coefficient_w_m2_k: float = 0.0,
        ambient_temperature_k: float = 293.15,
        emissivity: float = 0.0,
        volumetric_heat_generation_w_m3: float = 0.0,
    ) -> CalculationReceipt:
        """Dispatch a validated model calculation and return its complete receipt."""
        model = self.validator.model(model_id)
        assumptions: list[str] = list(model.get("assumptions", []))
        warnings: list[str] = []
        input_snapshot: dict[str, Any] = {}

        if model_id == CRITICAL_MODEL_ID:
            if composition is None:
                raise ValueError("composition is required for Andrews critical temperatures")
            result = critical_temperatures(composition, self.validator)
            input_snapshot["composition_mass_percent"] = composition.model_dump()
            reference = CRITICAL_REFERENCE
        elif model_id == MARTENSITE_MODEL_ID:
            if temperature_k is None or martensite_start_k is None:
                raise ValueError("temperature_k and martensite_start_k are required")
            if available_austenite_fraction is None:
                raise ValueError("available_austenite_fraction is required")
            result = {
                "martensite_fraction": martensite_fraction(
                    temperature_k,
                    martensite_start_k,
                    available_austenite_fraction,
                    self.validator,
                )
            }
            input_snapshot = {
                "temperature_k": temperature_k,
                "martensite_start_k": martensite_start_k,
                "available_austenite_fraction": available_austenite_fraction,
            }
            reference = MARTENSITE_REFERENCE
        elif model_id == TEMPERING_MODEL_ID:
            if temperature_k is None or duration_s is None or celsius_constant is None:
                raise ValueError(
                    "temperature_k, duration_s, and celsius_constant are required"
                )
            result = {
                "hollomon_jaffe_parameter": hollomon_jaffe_parameter(
                    temperature_k,
                    duration_s,
                    celsius_constant,
                    self.validator,
                )
            }
            input_snapshot = {
                "temperature_k": temperature_k,
                "duration_s": duration_s,
                "celsius_constant": celsius_constant,
            }
            valid_domain = model["valid_domain"]
            if valid_domain.get("process"):
                assumptions.append(valid_domain["process"])
            if valid_domain.get("temperature_k"):
                lower, upper = valid_domain["temperature_k"]
                assumptions.append(
                    f"Temperature domain: {lower} K to {upper} K."
                )
            reference = TEMPERING_REFERENCE
        elif model_id == DIFFUSION_MODEL_ID:
            if (
                temperature_k is None
                or pre_exponential_m2_s is None
                or activation_energy_j_mol is None
            ):
                raise ValueError(
                    "temperature_k, pre_exponential_m2_s, and "
                    "activation_energy_j_mol are required"
                )
            value = arrhenius_diffusivity_m2_s(
                temperature_k,
                pre_exponential_m2_s,
                activation_energy_j_mol,
                self.validator,
            )
            result = {"diffusivity_m2_s": value}
            input_snapshot = {
                "temperature_k": temperature_k,
                "pre_exponential_m2_s": pre_exponential_m2_s,
                "activation_energy_j_mol": activation_energy_j_mol,
            }
            reference = DIFFUSION_REFERENCE
        elif model_id == HEAT_TRANSFER_MODEL_ID:
            required = {
                "initial_temperature_k": initial_temperature_k,
                "density_kg_m3": density_kg_m3,
                "specific_heat_j_kg_k": specific_heat_j_kg_k,
                "conductivity_w_m_k": conductivity_w_m_k,
                "dx_m": dx_m,
                "dt_s": dt_s,
                "steps": steps,
                "geometry": geometry,
            }
            missing = [name for name, value in required.items() if value is None]
            if missing:
                raise ValueError(f"Missing heat-transfer inputs: {', '.join(missing)}")
            profile = solve_heat_transfer_1d(
                initial_temperature_k,
                density_kg_m3,
                specific_heat_j_kg_k,
                conductivity_w_m_k,
                dx_m,
                dt_s,
                steps,
                geometry=geometry,
                convection_coefficient_w_m2_k=convection_coefficient_w_m2_k,
                ambient_temperature_k=ambient_temperature_k,
                emissivity=emissivity,
                volumetric_heat_generation_w_m3=volumetric_heat_generation_w_m3,
                validator=self.validator,
            )
            result = {
                "surface_temperature_k": profile["surface_temperature_k"][-1],
                "core_temperature_k": profile["core_temperature_k"][-1],
            }
            input_snapshot = {
                **required,
                "convection_coefficient_w_m2_k": convection_coefficient_w_m2_k,
                "ambient_temperature_k": ambient_temperature_k,
                "emissivity": emissivity,
                "volumetric_heat_generation_w_m3": volumetric_heat_generation_w_m3,
            }
            assumptions.extend(model.get("assumptions", []))
            reference = HEAT_TRANSFER_REFERENCE
        else:
            raise ValueError(f"No calculation implementation is available for {model_id}")

        uncertainty_interval = {
            key: (
                min(value - abs(value) * 0.001, value + abs(value) * 0.001),
                max(value - abs(value) * 0.001, value + abs(value) * 0.001),
            )
            for key, value in result.items()
        }
        assumptions.append(
            "Reported interval is a ±0.1% numerical envelope, not an experimentally "
            "validated confidence interval."
        )
        result_units = {
            CRITICAL_MODEL_ID: {"Ac1": "K", "Ac3": "K", "Ms": "K"},
            MARTENSITE_MODEL_ID: {"martensite_fraction": "dimensionless"},
            TEMPERING_MODEL_ID: {"hollomon_jaffe_parameter": "K"},
            DIFFUSION_MODEL_ID: {"diffusivity_m2_s": "m^2/s"},
            HEAT_TRANSFER_MODEL_ID: {
                "surface_temperature_k": "K",
                "core_temperature_k": "K",
            },
        }[model_id]
        uncertainty_std = {
            key: (upper - lower) / (2.0 * 1.96)
            for key, (lower, upper) in uncertainty_interval.items()
        }
        return CalculationReceipt(
            reference_doi=(
                MARTENSITE_REFERENCE.partition("DOI: ")[2]
                if model_id == MARTENSITE_MODEL_ID
                else None
            ),
            reference=reference,
            model_id=model_id,
            model_version=model["version"],
            assumptions=assumptions,
            input_snapshot=input_snapshot,
            result_value_si=result,
            result_unit_si=result_units,
            uncertainty_std=uncertainty_std,
            confidence_interval_95=uncertainty_interval,
            domain_status="in_domain",
            warnings=warnings,
        )


class CorePredictionOrchestrator:
    """Run registry-approved calculations with input uncertainty propagation."""

    MONTE_CARLO_SAMPLES = 1000

    def __init__(
        self,
        validator: DomainValidator | None = None,
        *,
        random_seed: int | None = None,
        calibrator: Any | None = None,
    ) -> None:
        self.validator = validator or DomainValidator()
        self.calculator = PredictionOrchestrator(self.validator)
        self.random = np.random.default_rng(random_seed)
        self.calibrator = calibrator

    def run_critical_temperatures(
        self,
        heat: HeatRecord,
        *,
        input_uncertainties: dict[str, float] | None = None,
    ) -> CalculationReceipt:
        """Calculate Andrews critical temperatures from a traceable heat record."""
        if heat.composition is None:
            raise ValueError("heat.composition is required for critical temperatures")
        receipt = self.calculate(
            CRITICAL_MODEL_ID,
            composition=heat.composition,
            input_uncertainties=input_uncertainties,
        )
        snapshot = receipt.input_snapshot.copy()
        snapshot["heat_record"] = {
            "tenant_id": heat.tenant_id,
            "heat_id": heat.heat_id,
            "steel_grade": heat.steel_grade,
            "initial_microstructure": heat.initial_microstructure,
            "austenitizing_temp_K": heat.austenitizing_temp_K,
            "grain_size_astm": heat.grain_size_astm,
            "source_doc": heat.source_doc,
        }
        return receipt.model_copy(update={"input_snapshot": snapshot})

    def _sample_inputs(
        self,
        inputs: dict[str, Any],
        uncertainties: dict[str, float],
    ) -> dict[str, Any]:
        """Draw one normal sample, rejecting unknown and invalid uncertainty keys."""
        sampled = inputs.copy()
        for name, standard_deviation in uncertainties.items():
            if (
                not isinstance(standard_deviation, (int, float))
                or isinstance(standard_deviation, bool)
                or not math.isfinite(standard_deviation)
                or standard_deviation < 0.0
            ):
                raise ValueError(f"Uncertainty for {name} must be finite and non-negative")
            if "." in name:
                parent, element = name.split(".", maxsplit=1)
                if parent != "composition" or not isinstance(
                    sampled.get("composition"), ChemicalComposition
                ):
                    raise ValueError(f"Unsupported uncertain input {name!r}")
                composition_values = sampled["composition"].model_dump()
                if element not in composition_values:
                    raise ValueError(f"Unknown composition element {element!r}")
                composition_values[element] = float(
                    self.random.normal(
                        composition_values[element], standard_deviation
                    )
                )
                sampled["composition"] = ChemicalComposition(**composition_values)
                continue
            if name not in sampled:
                raise ValueError(f"Unknown uncertain input {name!r}")
            value = sampled[name]
            if isinstance(value, bool):
                raise ValueError(f"Input {name!r} is not a continuous numeric value")
            if isinstance(value, (int, float)):
                sampled[name] = float(self.random.normal(value, standard_deviation))
            elif name == "initial_temperature_k" and isinstance(value, list):
                offset = float(self.random.normal(0.0, standard_deviation))
                sampled[name] = [temperature + offset for temperature in value]
            else:
                raise ValueError(f"Input {name!r} is not a continuous numeric value")
        return sampled

    def calculate(
        self,
        model_id: str,
        *,
        input_uncertainties: dict[str, float] | None = None,
        calibration_features: list[float] | None = None,
        calibration_target: str | None = None,
        **model_inputs: Any,
    ) -> CalculationReceipt:
        """Select, validate, calculate, and return a reproducible Monte Carlo receipt."""
        self.validator.model(model_id)
        uncertainties = input_uncertainties or {}
        baseline = self.calculator.calculate(model_id, **model_inputs)

        if uncertainties:
            samples: dict[str, list[float]] = {
                key: [] for key in baseline.result_si
            }
            for _ in range(self.MONTE_CARLO_SAMPLES):
                sample_inputs = self._sample_inputs(model_inputs, uncertainties)
                sample_receipt = self.calculator.calculate(
                    model_id, **sample_inputs
                )
                for key, value in sample_receipt.result_si.items():
                    samples[key].append(value)
        else:
            samples = {key: [value] for key, value in baseline.result_si.items()}

        warnings = list(baseline.warnings)
        if self.calibrator is not None:
            if calibration_features is None:
                raise ValueError(
                    "calibration_features are required when a calibrator is configured"
                )
            target = calibration_target
            if target is None:
                if len(samples) != 1:
                    raise ValueError(
                        "calibration_target is required for multi-output calculations"
                    )
                target = next(iter(samples))
            if target not in samples:
                raise ValueError(f"Unknown calibration target {target!r}")
            adjusted: list[float] = []
            for value in samples[target]:
                prediction = self.calibrator.predict(calibration_features, value)
                adjusted.append(prediction.value)
                if prediction.warning and prediction.warning not in warnings:
                    warnings.append(prediction.warning)
            samples[target] = adjusted

        means = {key: float(np.mean(values)) for key, values in samples.items()}
        uncertainty_std = {
            key: (
                float(np.std(values, ddof=1))
                if len(values) > 1
                else 0.0
            )
            for key, values in samples.items()
        }
        intervals = {
            key: (
                float(np.quantile(values, 0.025)),
                float(np.quantile(values, 0.975)),
            )
            for key, values in samples.items()
        }
        assumptions = [
            item
            for item in baseline.assumptions
            if not item.startswith("Reported interval is a ±0.1% numerical envelope")
        ]
        if uncertainties:
            assumptions.append(
                "Input uncertainties are propagated as independent normal "
                f"distributions using {self.MONTE_CARLO_SAMPLES} samples."
            )
        else:
            assumptions.append(
                "No input uncertainty was supplied; confidence intervals collapse "
                "to deterministic point estimates."
            )
        snapshot = baseline.input_snapshot.copy()
        if uncertainties:
            snapshot["input_uncertainties"] = uncertainties.copy()
            snapshot["monte_carlo_samples"] = self.MONTE_CARLO_SAMPLES
        return baseline.model_copy(
            update={
                "input_snapshot": snapshot,
                "result_value_si": means,
                "uncertainty_std": uncertainty_std,
                "confidence_interval_95": intervals,
                "warnings": warnings,
                "domain_status": "in_domain",
                "assumptions": assumptions,
            }
        )
