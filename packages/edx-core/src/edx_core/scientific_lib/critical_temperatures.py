"""Andrews (1965) empirical critical-temperature equations."""

from edx_core.contracts.schemas import ChemicalComposition
from edx_core.validation_center.guards import DomainValidator

MODEL_ID = "EDX-CRIT-ANDREWS-1965"
REFERENCE = (
    "Andrews, K. W. (1965), Empirical formulae for the calculation of some "
    "transformation temperatures, JISI, 203, 721-727."
)


def ac1_k(
    composition: ChemicalComposition, validator: DomainValidator
) -> float:
    """Calculate Ac1 [K] from the Andrews (1965) wt.% equation including W."""
    validator.validate_composition(MODEL_ID, composition)
    value_c = (
        723.0
        - 10.7 * composition.Mn
        - 16.9 * composition.Ni
        + 29.1 * composition.Si
        + 16.9 * composition.Cr
        + 6.38 * composition.W
    )
    return value_c + 273.15


def ac3_k(
    composition: ChemicalComposition, validator: DomainValidator
) -> float:
    """Calculate Ac3 [K] from 910-203√C-15.2Ni+44.7Si+104V+31.5Mo+13.1W [°C]+273.15; Andrews, JISI 203 (1965), 721-727."""
    validator.validate_composition(MODEL_ID, composition)
    value_c = (
        910.0
        - 203.0 * composition.C**0.5
        - 15.2 * composition.Ni
        + 44.7 * composition.Si
        + 104.0 * composition.V
        + 31.5 * composition.Mo
        + 13.1 * composition.W
    )
    return value_c + 273.15


def martensite_start_k(
    composition: ChemicalComposition, validator: DomainValidator
) -> float:
    """Calculate Ms [K] from 539-423C-30.4Mn-17.7Ni-12.1Cr-7.5Mo [°C]+273.15; Andrews, JISI 203 (1965), 721-727."""
    validator.validate_composition(MODEL_ID, composition)
    value_c = (
        539.0
        - 423.0 * composition.C
        - 30.4 * composition.Mn
        - 17.7 * composition.Ni
        - 12.1 * composition.Cr
        - 7.5 * composition.Mo
    )
    return value_c + 273.15


def critical_temperatures(
    composition: ChemicalComposition, validator: DomainValidator
) -> dict[str, float]:
    """Return Andrews Ac1, Ac3, Ms in K for mass-% composition; Andrews, JISI 203 (1965), 721-727."""
    validator.validate_composition(MODEL_ID, composition)
    return {
        "Ac1": ac1_k(composition, validator),
        "Ac3": ac3_k(composition, validator),
        "Ms": martensite_start_k(composition, validator),
    }
