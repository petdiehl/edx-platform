"""Koistinen-Marburger martensitic transformation model."""

import math

from edx_core.validation_center.guards import DomainValidator

MODEL_ID = "EDX-MART-KM-1959"
REFERENCE = (
    "Koistinen, D. P. & Marburger, R. E. (1959), Acta Metallurgica, 7, 59-60. "
    "DOI: 10.1016/0001-6160(59)90170-1."
)
ALPHA_PER_K = 0.011


def martensite_fraction(
    temperature_k: float,
    martensite_start_k: float,
    available_austenite_fraction: float,
    validator: DomainValidator,
) -> float:
    """Calculate f_m=f_γ,disp[1-exp(-α(Ms-T))] for T,Ms [K], α [K^-1]; Koistinen & Marburger, Acta Metall. 7 (1959), 59-60, DOI 10.1016/0001-6160(59)90170-1."""
    validator.validate_temperature_relation(
        MODEL_ID, temperature_k, martensite_start_k
    )
    validator.validate_metallurgical_state(
        MODEL_ID,
        {"available_austenite_fraction": available_austenite_fraction},
    )
    validator.validate_fraction(
        MODEL_ID, "available_austenite_fraction", available_austenite_fraction
    )
    fraction = available_austenite_fraction * (
        1.0 - math.exp(-ALPHA_PER_K * (martensite_start_k - temperature_k))
    )
    return min(1.0, max(0.0, fraction))
