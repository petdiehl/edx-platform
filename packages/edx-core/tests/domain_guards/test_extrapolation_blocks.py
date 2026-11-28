"""Negative cases for model-registry domain enforcement."""

import pytest

from edx_core.contracts.schemas import ChemicalComposition
from edx_core.physics_engine.tempering import hollomon_jaffe_parameter
from edx_core.scientific_lib.critical_temperatures import critical_temperatures
from edx_core.validation_center.guards import DomainValidator, OutOfDomainError


def test_high_alloy_tool_steel_outside_low_alloy_calibration() -> None:
    """The Andrews low-alloy model rejects tool steel with 5% Cr and 1.3% Mo."""
    composition = ChemicalComposition(C=0.4, Cr=5.0, Mo=1.3)
    with pytest.raises(OutOfDomainError, match="Cr=5.0"):
        critical_temperatures(composition, DomainValidator())


def test_registered_thermal_domain_blocks_extrapolation() -> None:
    """Arrhenius-model temperatures outside its registered range are rejected."""
    validator = DomainValidator()
    with pytest.raises(OutOfDomainError):
        validator.validate_temperature("EDX-DIFF-FICK-1975", 600.0)
    with pytest.raises(OutOfDomainError):
        validator.validate_temperature("EDX-DIFF-FICK-1975", 1500.0)
    with pytest.raises(OutOfDomainError):
        validator.validate_temperature("EDX-TEMP-HJ-1945", 400.0)
    with pytest.raises(OutOfDomainError):
        hollomon_jaffe_parameter(1000.0, 3600.0, 20.0)


def test_unregistered_composition_elements_and_microstructures_are_blocked() -> None:
    validator = DomainValidator()
    with pytest.raises(OutOfDomainError, match="not calibrated"):
        validator.validate_composition(
            "EDX-CRIT-ANDREWS-1965", ChemicalComposition(C=0.2, Al=0.1)
        )
    validator.validate_metallurgical_state(
        "EDX-MART-KM-1959", "austenite"
    )
    with pytest.raises(OutOfDomainError, match="initial_microstructure"):
        validator.validate_metallurgical_state(
            "EDX-MART-KM-1959", "ferrite-pearlite"
        )
