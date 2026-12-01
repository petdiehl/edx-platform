"""Strict data contracts with safe conversion to SI units."""

import math
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

import pint
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


_UNIT_REGISTRY = pint.UnitRegistry()


def _si_value(value: Any, unit: str) -> float:
    """Convert a scalar or Pint quantity to the requested SI unit."""
    if isinstance(value, pint.Quantity):
        quantity = value
    elif isinstance(value, str):
        try:
            quantity = _UNIT_REGISTRY.Quantity(value)
        except (pint.errors.PintError, TypeError, ValueError) as error:
            raise ValueError(f"Invalid quantity {value!r} for {unit}") from error
    elif isinstance(value, (int, float)) and not isinstance(value, bool):
        quantity = value * _UNIT_REGISTRY(unit)
    else:
        raise ValueError(f"Expected a numeric SI value or quantity convertible to {unit}")
    try:
        converted = quantity.to(unit).magnitude
    except (pint.errors.PintError, TypeError, ValueError) as error:
        raise ValueError(f"Quantity must be convertible to {unit}") from error
    if isinstance(converted, bool) or not isinstance(converted, (int, float)):
        raise ValueError("Only scalar quantities are supported")
    return float(converted)


class StrictModel(BaseModel):
    """Base contract that rejects unknown fields and coercive input."""

    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class ChemicalComposition(StrictModel):
    """Mass-percent composition; every listed constituent defaults to 0 wt.%."""

    C: float = Field(default=0.0, ge=0.0, le=100.0)
    Mn: float = Field(default=0.0, ge=0.0, le=100.0)
    Si: float = Field(default=0.0, ge=0.0, le=100.0)
    Cr: float = Field(default=0.0, ge=0.0, le=100.0)
    Ni: float = Field(default=0.0, ge=0.0, le=100.0)
    Mo: float = Field(default=0.0, ge=0.0, le=100.0)
    V: float = Field(default=0.0, ge=0.0, le=100.0)
    W: float = Field(default=0.0, ge=0.0, le=100.0)
    Co: float = Field(default=0.0, ge=0.0, le=100.0)
    Al: float = Field(default=0.0, ge=0.0, le=100.0)
    Cu: float = Field(default=0.0, ge=0.0, le=100.0)
    P: float = Field(default=0.0, ge=0.0, le=100.0)
    S: float = Field(default=0.0, ge=0.0, le=100.0)

    @model_validator(mode="after")
    def total_not_above_100(self) -> "ChemicalComposition":
        """Require the reported mass percentages to sum to at most 100%."""
        if sum(self.model_dump().values()) > 100.0:
            raise ValueError("Chemical composition must sum to no more than 100 wt.%")
        return self

    def to_mass_fraction(self) -> dict[str, float]:
        """Return each reported element as a dimensionless mass fraction."""
        return {element: value / 100.0 for element, value in self.model_dump().items()}


class ThermalState(StrictModel):
    """Thermal state with temperature in kelvin and elapsed time in seconds."""

    T_K: float = Field(gt=0.0, allow_inf_nan=False)
    t_s: float = Field(ge=0.0, allow_inf_nan=False)

    @classmethod
    def from_celsius(cls, T_C: float, t_hours: float) -> "ThermalState":
        """Build a thermal state from Celsius and hours, converting to K and s."""
        for label, value in (("T_C", T_C), ("t_hours", t_hours)):
            if (
                isinstance(value, bool)
                or not isinstance(value, (int, float))
                or not math.isfinite(value)
            ):
                raise ValueError(f"{label} must be a finite number")
        return cls(T_K=T_C + 273.15, t_s=t_hours * 3600.0)

class ThermalCondition(StrictModel):
    """Thermal/process state represented internally in K, s, and Pa."""

    temperature_k: float = Field(gt=0.0)
    duration_s: float = Field(default=0.0, ge=0.0)
    pressure_pa: float = Field(default=101325.0, gt=0.0)

    @field_validator("temperature_k", mode="before")
    @classmethod
    def convert_temperature(cls, value: Any) -> float:
        """Convert an absolute temperature to kelvin without accepting offsets as SI."""
        return _si_value(value, "kelvin")

    @field_validator("duration_s", mode="before")
    @classmethod
    def convert_duration(cls, value: Any) -> float:
        """Convert a time quantity to seconds."""
        return _si_value(value, "second")

    @field_validator("pressure_pa", mode="before")
    @classmethod
    def convert_pressure(cls, value: Any) -> float:
        """Convert a pressure quantity to pascals."""
        return _si_value(value, "pascal")


class HeatRecord(StrictModel):
    """Traceable heat record, with legacy fields retained for stored records."""

    heat_id: str = Field(min_length=1)
    tenant_id: str = Field(min_length=1)
    steel_grade: str | None = Field(default=None, min_length=1)
    initial_microstructure: str | None = Field(default=None, min_length=1)
    austenitizing_temp_K: float | None = Field(
        default=None, gt=0.0, allow_inf_nan=False
    )
    grain_size_astm: float | None = Field(default=None, allow_inf_nan=False)
    source_doc: str | None = Field(default=None, min_length=1)
    furnace_id: str | None = Field(default=None, min_length=1)
    composition: ChemicalComposition | None = None
    thermal_condition: ThermalCondition | None = None
    source: str | None = Field(default=None, min_length=1)
    experimental_properties: dict[str, float] = Field(default_factory=dict)
    is_public_benchmark: bool = False

    @model_validator(mode="after")
    def require_complete_record_shape(self) -> "HeatRecord":
        """Accept current records with optional microstructure or complete legacy data."""
        current_required_fields = (
            self.steel_grade,
            self.austenitizing_temp_K,
            self.grain_size_astm,
            self.source_doc,
        )
        current_metadata = (
            *current_required_fields,
            self.initial_microstructure,
        )
        current_complete = all(value is not None for value in current_required_fields)
        legacy_fields = (
            self.furnace_id,
            self.composition,
            self.thermal_condition,
            self.source,
        )
        legacy_complete = all(value is not None for value in legacy_fields)
        if any(value is not None for value in current_metadata) and not current_complete:
            raise ValueError(
                "Current heat records require grade, austenitizing temperature, "
                "grain size, and source document"
            )
        if not current_complete and not legacy_complete:
            raise ValueError("HeatRecord requires a complete current or legacy shape")
        return self


class ExperimentalTest(StrictModel):
    """A tenant-owned experiment or explicitly public benchmark measurement."""

    tenant_id: str = Field(min_length=1)
    test_id: str = Field(min_length=1)
    heat_id: str = Field(min_length=1)
    furnace_id: str = Field(min_length=1)
    test_type: str = Field(min_length=1)
    result_value: float | None = Field(default=None, allow_inf_nan=False)
    result_unit: str = Field(min_length=1)
    is_public_benchmark: bool = False


class CalculationReceipt(StrictModel):
    """Immutable SI provenance envelope for a scientific calculation."""

    receipt_id: str = Field(default_factory=lambda: str(uuid4()), min_length=1)
    timestamp_utc: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    model_id: str = Field(min_length=1)
    model_version: str = Field(min_length=1)
    reference_doi: str | None = None
    input_snapshot: dict[str, Any]
    assumptions: list[str] = Field(default_factory=list)
    result_value_si: float | dict[str, float]
    result_unit_si: str | dict[str, str]
    uncertainty_std: float | dict[str, float]
    confidence_interval_95: (
        tuple[float, float] | dict[str, tuple[float, float]]
    )
    domain_status: str = "in_domain"
    warnings: list[str] = Field(default_factory=list)
    reference: str | None = None

    @field_validator("timestamp_utc")
    @classmethod
    def normalize_timestamp_utc(cls, value: datetime) -> datetime:
        """Require an aware timestamp and normalize it to UTC."""
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("timestamp_utc must include a timezone")
        return value.astimezone(timezone.utc)

    @property
    def result_si(self) -> dict[str, float]:
        """Compatibility alias for the original result mapping."""
        if isinstance(self.result_value_si, dict):
            return self.result_value_si
        return {"result": self.result_value_si}

    @property
    def uncertainty_interval(self) -> dict[str, tuple[float, float]]:
        """Compatibility alias for the original uncertainty mapping."""
        if isinstance(self.confidence_interval_95, dict):
            return self.confidence_interval_95
        return {"result": self.confidence_interval_95}

    @property
    def warning_flags(self) -> list[str]:
        """Compatibility alias for the original warning list."""
        return self.warnings
