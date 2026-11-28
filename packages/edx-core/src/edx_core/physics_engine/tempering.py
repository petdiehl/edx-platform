"""Hollomon-Jaffe equivalent tempering parameter."""

import math

from edx_core.validation_center.guards import DomainValidator

MODEL_ID = "EDX-TEMP-HJ-1945"
REFERENCE = (
    "Hollomon, J. H. & Jaffe, L. C. (1945), Time-temperature relations in "
    "tempering steel, Metals Technology, H.T. 1010."
)


def hollomon_jaffe_parameter(
    temperature_k: float,
    duration_s: float,
    celsius_constant: float,
    validator: DomainValidator | None = None,
) -> float:
    """Calculate P=T[C+log10(t_h)] in K, converting t from s to h; Hollomon & Jaffe, Metals Technology (1945), H.T. 1010."""
    domain_validator = validator or DomainValidator()
    model = domain_validator.model(MODEL_ID)
    if not model.get("valid_domain", {}).get("process"):
        raise ValueError(f"Tempering process domain is not registered for {MODEL_ID}")
    domain_validator.validate_temperature(MODEL_ID, temperature_k)
    if not math.isfinite(temperature_k) or temperature_k <= 0.0:
        raise ValueError("Absolute tempering temperature must be greater than 0 K")
    if not math.isfinite(duration_s) or duration_s <= 0.0:
        raise ValueError("Tempering duration must be greater than 0 s")
    if not math.isfinite(celsius_constant):
        raise ValueError("The Hollomon-Jaffe C constant must be finite")
    duration_hours = duration_s / 3600.0
    return temperature_k * (celsius_constant + math.log10(duration_hours))
