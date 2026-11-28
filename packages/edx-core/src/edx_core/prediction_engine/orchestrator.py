"""Registry-driven scientific calculations with mandatory provenance receipts."""

from typing import Any

from edx_core.contracts.schemas import (
    CalculationReceipt,
    ChemicalComposition,
)
from edx_core.physics_engine.diffusion import (
    MODEL_ID as DIFFUSION_MODEL_ID,
    REFERENCE as DIFFUSION_REFERENCE,
    arrhenius_diffusivity_m2_s,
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
