"""Domain guards loaded from the version-controlled model registry."""

import math
from pathlib import Path
from typing import Any

import yaml

from edx_core.contracts.schemas import ChemicalComposition


class OutOfDomainError(ValueError):
    """Raised when an input lies outside a model's registered validity domain."""

    def __init__(
        self,
        message: str,
        *,
        model_id: str | None = None,
        limit: str | None = None,
        value: Any = None,
        bounds: Any = None,
    ) -> None:
        super().__init__(message)
        self.model_id = model_id
        self.limit = limit
        self.value = value
        self.bounds = bounds


class DomainValidator:
    """Validate model inputs against the master YAML registry."""

    def __init__(self, registry_path: str | Path | None = None) -> None:
        """Load the catalog from an explicit path or the installed source tree."""
        if registry_path is None:
            registry_path = Path(__file__).resolve().parents[3] / "model_registry.yaml"
        self.registry_path = Path(registry_path)
        with self.registry_path.open(encoding="utf-8") as registry_file:
            self.registry: dict[str, Any] = yaml.safe_load(registry_file)
        if not isinstance(self.registry, dict) or not isinstance(
            self.registry.get("models"), dict
        ):
            raise ValueError(f"Invalid model registry: {self.registry_path}")

    def model(self, model_id: str) -> dict[str, Any]:
        """Return a registered model or reject an unknown identifier."""
        try:
            return self.registry["models"][model_id]
        except KeyError as error:
            raise OutOfDomainError(f"Model {model_id!r} is not registered") from error

    def validate_composition(
        self, model_id: str, composition: ChemicalComposition
    ) -> None:
        """Reject constituents outside the model's declared mass-percent bounds."""
        model = self.model(model_id)
        limits = model.get("valid_domain", {}).get("composition_mass_percent", {})
        if not isinstance(limits, dict) or not limits:
            raise OutOfDomainError(
                f"Composition domain is not registered for model {model_id}"
            )
        values = composition.model_dump()
        unknown_nonzero = [
            element
            for element, value in values.items()
            if value != 0.0 and element not in limits
        ]
        if unknown_nonzero:
            element = unknown_nonzero[0]
            raise OutOfDomainError(
                f"Composition elements {', '.join(unknown_nonzero)} are not "
                f"calibrated for model {model_id}",
                model_id=model_id,
                limit=f"composition_mass_percent.{element}",
                value=values[element],
            )
        for element, bounds in limits.items():
            if element not in values or not isinstance(bounds, list) or len(bounds) != 2:
                raise ValueError(
                    f"Invalid composition domain for {element!r} in model {model_id}"
                )
            value = values[element]
            lower, upper = bounds
            if not lower <= value <= upper:
                raise OutOfDomainError(
                    f"{element}={value} wt.% is outside [{lower}, {upper}] "
                    f"for model {model_id}",
                    model_id=model_id,
                    limit=f"composition_mass_percent.{element}",
                    value=value,
                    bounds=[lower, upper],
                )

    def validate_temperature(self, model_id: str, temperature_k: float) -> None:
        """Reject absolute temperatures outside the registered model range."""
        model = self.model(model_id)
        limits = model.get("valid_domain", {}).get("temperature_k")
        if (
            not isinstance(temperature_k, (int, float))
            or isinstance(temperature_k, bool)
            or not math.isfinite(temperature_k)
            or temperature_k <= 0.0
        ):
            raise OutOfDomainError("temperature_k must be finite and greater than 0 K")
        if not isinstance(limits, list) or len(limits) != 2:
            raise OutOfDomainError(
                f"Temperature domain is not registered for model {model_id}",
                model_id=model_id,
                limit="temperature_k",
                value=temperature_k,
            )
        if not limits[0] <= temperature_k <= limits[1]:
            raise OutOfDomainError(
                f"temperature_k={temperature_k} K is outside "
                f"[{limits[0]}, {limits[1]}] for model {model_id}",
                model_id=model_id,
                limit="temperature_k",
                value=temperature_k,
                bounds=limits,
            )

    def validate_parameter(self, model_id: str, feature: str, value: float) -> None:
        """Validate a finite scalar against an explicit registered interval."""
        model = self.model(model_id)
        limits = model.get("valid_domain", {}).get(feature)
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            or not isinstance(limits, list)
            or len(limits) != 2
            or value < limits[0]
            or value > limits[1]
        ):
            raise OutOfDomainError(
                f"{feature}={value} is outside the registered domain for {model_id}",
                model_id=model_id,
                limit=feature,
                value=value,
                bounds=limits,
            )

    def validate_temperature_relation(
        self, model_id: str, temperature_k: float, martensite_start_k: float
    ) -> None:
        """Check a registered temperature-to-transformation relation."""
        model = self.model(model_id)
        relation = model.get("valid_domain", {}).get("temperature_relation")
        if relation != "temperature_k < martensite_start_k":
            raise OutOfDomainError(
                f"Temperature relation is not registered for model {model_id}"
            )
        for label, value in (
            ("temperature_k", temperature_k),
            ("martensite_start_k", martensite_start_k),
        ):
            if (
                not isinstance(value, (int, float))
                or isinstance(value, bool)
                or not math.isfinite(value)
                or value <= 0.0
            ):
                raise OutOfDomainError(
                    f"{label} must be finite and greater than 0 K",
                    model_id=model_id,
                    limit=label,
                    value=value,
                    bounds=[0.0, None],
                )
        if temperature_k >= martensite_start_k:
            raise OutOfDomainError(
                f"temperature_k={temperature_k} K must be below "
                f"martensite_start_k={martensite_start_k} K",
                model_id=model_id,
                limit="temperature_relation",
                value={
                    "temperature_k": temperature_k,
                    "martensite_start_k": martensite_start_k,
                },
                bounds="temperature_k < martensite_start_k",
            )

    def validate_fraction(self, model_id: str, feature: str, value: float) -> None:
        """Reject fractions outside a named registered [0, 1] model interval."""
        model = self.model(model_id)
        limits = model.get("valid_domain", {}).get(feature)
        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
            or not isinstance(limits, list)
            or len(limits) != 2
            or not limits[0] <= value <= limits[1]
        ):
            raise OutOfDomainError(
                f"{feature}={value} is outside the registered domain for {model_id}",
                model_id=model_id,
                limit=feature,
                value=value,
                bounds=limits,
            )

    def validate_metallurgical_state(
        self,
        model_id: str,
        state: str | dict[str, Any],
        feature: str = "initial_microstructure",
    ) -> None:
        """Validate metallurgical-state values against explicit registry entries."""
        model = self.model(model_id)
        domains = model.get("valid_domain", {}).get("metallurgical_state")
        if not isinstance(domains, dict):
            raise OutOfDomainError(
                f"Metallurgical-state domain is not registered for model {model_id}"
            )
        values = state if isinstance(state, dict) else {feature: state}
        if not values:
            raise OutOfDomainError("At least one metallurgical-state value is required")
        for name, value in values.items():
            limits = domains.get(name)
            if isinstance(limits, list) and all(
                isinstance(bound, (int, float)) and not isinstance(bound, bool)
                for bound in limits
            ):
                is_valid = (
                    len(limits) == 2
                    and isinstance(value, (int, float))
                    and not isinstance(value, bool)
                    and math.isfinite(value)
                    and limits[0] <= value <= limits[1]
                )
            elif isinstance(limits, list):
                is_valid = value in limits
            else:
                is_valid = limits is not None and value == limits
            if not is_valid:
                raise OutOfDomainError(
                    f"{name}={value!r} is outside the registered metallurgical-state "
                    f"domain for model {model_id}",
                    model_id=model_id,
                    limit=f"metallurgical_state.{name}",
                    value=value,
                    bounds=limits,
                )

    def validate_heat_record(self, model_id: str, record: Any) -> None:
        """Validate the applicable composition, temperature, and state fields."""
        self.model(model_id)
        composition = getattr(record, "composition", None)
        if composition is not None:
            self.validate_composition(model_id, composition)

        temperature_k = getattr(record, "austenitizing_temp_K", None)
        if temperature_k is None:
            thermal_condition = getattr(record, "thermal_condition", None)
            temperature_k = getattr(thermal_condition, "temperature_k", None)
        if temperature_k is not None:
            self.validate_temperature(model_id, temperature_k)

        microstructure = getattr(record, "initial_microstructure", None)
        if microstructure is not None:
            self.validate_metallurgical_state(model_id, microstructure)
