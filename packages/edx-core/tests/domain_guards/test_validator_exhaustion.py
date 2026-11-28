"""Exhaustive negative and positive checks for registry domain guards."""

import math

import pytest

from edx_core.contracts.schemas import (
    ChemicalComposition,
    HeatRecord,
    ThermalCondition,
)
from edx_core.validation_center.guards import DomainValidator, OutOfDomainError


def _custom_validator() -> DomainValidator:
    validator = DomainValidator()
    validator.registry["models"]["CUSTOM"] = {
        "version": "1",
        "valid_domain": {
            "composition_mass_percent": {"C": [0.0, 1.0]},
            "temperature_k": [1.0, 2000.0],
            "value": [0.0, 10.0],
            "temperature_relation": "temperature_k < martensite_start_k",
            "available_austenite_fraction": [0.0, 1.0],
            "metallurgical_state": {
                "initial_microstructure": ["austenite"],
                "grain_size_astm": [1.0, 20.0],
                "phase": "ferrite",
            },
        },
    }
    return validator


def test_registry_loading_and_malformed_domain_errors(tmp_path) -> None:
    invalid_registry = tmp_path / "registry.yaml"
    invalid_registry.write_text("- invalid\n", encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid model registry"):
        DomainValidator(invalid_registry)

    validator = _custom_validator()
    with pytest.raises(OutOfDomainError, match="not registered"):
        validator.model("MISSING")
    validator.registry["models"]["NO-COMPOSITION"] = {
        "version": "1",
        "valid_domain": {},
    }
    with pytest.raises(OutOfDomainError, match="Composition domain"):
        validator.validate_composition(
            "NO-COMPOSITION", ChemicalComposition(C=0.1)
        )
    validator.registry["models"]["BAD-COMPOSITION"] = {
        "version": "1",
        "valid_domain": {"composition_mass_percent": {"C": [0.0]}},
    }
    with pytest.raises(ValueError, match="Invalid composition domain"):
        validator.validate_composition(
            "BAD-COMPOSITION", ChemicalComposition(C=0.1)
        )
    with pytest.raises(OutOfDomainError, match="outside"):
        validator.validate_composition(
            "CUSTOM", ChemicalComposition(C=1.1)
        )


@pytest.mark.parametrize("temperature", [0.0, -1.0, math.nan, math.inf, True])
def test_temperature_guards_reject_invalid_absolute_temperatures(
    temperature: float,
) -> None:
    validator = _custom_validator()
    with pytest.raises(OutOfDomainError):
        validator.validate_temperature("CUSTOM", temperature)


def test_temperature_and_parameter_domains_are_registered_and_bounded() -> None:
    validator = _custom_validator()
    validator.validate_temperature("CUSTOM", 100.0)
    with pytest.raises(OutOfDomainError, match="not registered"):
        validator.validate_temperature("NO-COMPOSITION", 100.0)
    with pytest.raises(OutOfDomainError, match="outside"):
        validator.validate_temperature("CUSTOM", 2100.0)
    validator.validate_parameter("CUSTOM", "value", 5.0)
    for bad_value in (True, math.nan, -1.0, 11.0):
        with pytest.raises(OutOfDomainError):
            validator.validate_parameter("CUSTOM", "value", bad_value)
    with pytest.raises(OutOfDomainError):
        validator.validate_parameter("CUSTOM", "missing", 1.0)


def test_temperature_relation_requires_registered_order_and_positive_kelvin() -> None:
    validator = _custom_validator()
    validator.validate_temperature_relation("CUSTOM", 400.0, 500.0)
    with pytest.raises(OutOfDomainError, match="not registered"):
        validator.validate_temperature_relation("NO-COMPOSITION", 400.0, 500.0)
    for temperature, martensite_start in (
        (0.0, 500.0),
        (math.nan, 500.0),
        (500.0, 500.0),
    ):
        with pytest.raises(OutOfDomainError):
            validator.validate_temperature_relation(
                "CUSTOM", temperature, martensite_start
            )


def test_fraction_and_metallurgical_state_domains() -> None:
    validator = _custom_validator()
    validator.validate_fraction("CUSTOM", "available_austenite_fraction", 0.5)
    for value in (True, math.inf, -0.1, 1.1):
        with pytest.raises(OutOfDomainError):
            validator.validate_fraction(
                "CUSTOM", "available_austenite_fraction", value
            )
    with pytest.raises(OutOfDomainError):
        validator.validate_fraction("CUSTOM", "missing", 0.5)

    validator.validate_metallurgical_state("CUSTOM", "austenite")
    validator.validate_metallurgical_state(
        "CUSTOM",
        {"initial_microstructure": "austenite", "grain_size_astm": 8.0},
    )
    validator.validate_metallurgical_state("CUSTOM", "ferrite", feature="phase")
    with pytest.raises(OutOfDomainError, match="not registered"):
        validator.validate_metallurgical_state("NO-COMPOSITION", "austenite")
    with pytest.raises(OutOfDomainError, match="At least one"):
        validator.validate_metallurgical_state("CUSTOM", {})
    with pytest.raises(OutOfDomainError, match="outside"):
        validator.validate_metallurgical_state(
            "CUSTOM", {"grain_size_astm": math.nan}
        )
    with pytest.raises(OutOfDomainError, match="outside"):
        validator.validate_metallurgical_state(
            "CUSTOM", {"initial_microstructure": "pearlite"}
        )


def test_heat_record_validation_handles_current_and_legacy_contracts() -> None:
    validator = _custom_validator()
    current = HeatRecord(
        tenant_id="tenant-a",
        heat_id="current-1",
        steel_grade="AISI 1045",
        initial_microstructure="austenite",
        austenitizing_temp_K=900.0,
        grain_size_astm=8.0,
        source_doc="record-1",
    )
    validator.validate_heat_record("CUSTOM", current)

    legacy = HeatRecord(
        tenant_id="tenant-a",
        heat_id="legacy-1",
        furnace_id="furnace-a",
        composition=ChemicalComposition(C=0.5),
        thermal_condition=ThermalCondition(temperature_k=900.0),
        source="old record",
    )
    validator.validate_heat_record("CUSTOM", legacy)
    with pytest.raises(OutOfDomainError):
        validator.validate_heat_record("CUSTOM", current.model_copy(
            update={"initial_microstructure": "martensite"}
        ))
