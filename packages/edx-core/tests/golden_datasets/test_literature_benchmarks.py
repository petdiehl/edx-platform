"""Regression checks against published empirical equation values."""

import pytest

from edx_core.contracts.schemas import ChemicalComposition
from edx_core.physics_engine.diffusion import arrhenius_diffusivity_m2_s
from edx_core.physics_engine.martensite import martensite_fraction
from edx_core.physics_engine.tempering import hollomon_jaffe_parameter
from edx_core.scientific_lib.critical_temperatures import critical_temperatures
from edx_core.validation_center.guards import DomainValidator


def test_andrews_equations_for_carbon_steel_example() -> None:
    """Check all Andrews equations and Celsius-to-kelvin conversion to <0.1%."""
    composition = ChemicalComposition(C=0.20, Mn=0.50, Si=0.25, Cr=0.10)
    result = critical_temperatures(composition, DomainValidator())
    published_equation_values_k = {
        "Ac1": 999.765,
        "Ac3": 1103.5406401135,
        "Ms": 711.14,
    }
    for name, expected_k in published_equation_values_k.items():
        assert abs(result[name] - expected_k) / expected_k < 0.001


def test_andrews_ac1_includes_tungsten_contribution() -> None:
    """The Andrews Ac1 relation includes the published tungsten coefficient."""
    validator = DomainValidator()
    base = critical_temperatures(
        ChemicalComposition(C=0.2, Mn=0.5), validator
    )["Ac1"]
    with_tungsten = critical_temperatures(
        ChemicalComposition(C=0.2, Mn=0.5, W=1.0), validator
    )["Ac1"]

    assert with_tungsten - base == pytest.approx(6.38)


def test_koistinen_marburger_and_hollomon_jaffe_reference_equations() -> None:
    """Reproduce the canonical KM and HJ equation values with <0.1% error."""
    validator = DomainValidator()
    actual_martensite = martensite_fraction(400.0, 500.0, 0.8, validator)
    assert abs(actual_martensite - 0.5337031330) / 0.5337031330 < 0.001

    actual_parameter = hollomon_jaffe_parameter(800.0, 7200.0, 20.0)
    assert abs(actual_parameter - 16240.8239965312) / 16240.8239965312 < 0.001


def test_arrhenius_diffusivity_reference_value() -> None:
    """Reproduce a reference Arrhenius evaluation in the registered range."""
    actual = arrhenius_diffusivity_m2_s(
        1000.0, 1.0e-4, 100000.0, DomainValidator()
    )
    assert actual == pytest.approx(5.979129887968594e-10, rel=1e-12)
