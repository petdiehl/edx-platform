"""Seed public composition-range benchmarks for common reference steels."""

from typing import Final

from edx_core.materials_db.repository import InMemoryMaterialsRepository

PUBLIC_BENCHMARK_TENANT: Final = "edx-public-benchmarks"

PUBLIC_STEELS: Final[dict[str, dict[str, object]]] = {
    "AISI 1045": {
        "composition_ranges_mass_percent": {
            "C": (0.43, 0.50),
            "Mn": (0.60, 0.90),
            "Si": (0.15, 0.35),
            "P": (0.0, 0.04),
            "S": (0.0, 0.05),
        },
        "references": ("SAE J404, Chemical Compositions of SAE Alloy Steels",),
    },
    "AISI 4140": {
        "composition_ranges_mass_percent": {
            "C": (0.38, 0.43),
            "Mn": (0.75, 1.00),
            "Si": (0.15, 0.35),
            "Cr": (0.80, 1.10),
            "Mo": (0.15, 0.25),
            "P": (0.0, 0.04),
            "S": (0.0, 0.04),
        },
        "references": ("SAE J404, Chemical Compositions of SAE Alloy Steels",),
    },
    "AISI 4340": {
        "composition_ranges_mass_percent": {
            "C": (0.38, 0.43),
            "Mn": (0.60, 0.80),
            "Si": (0.15, 0.35),
            "Ni": (1.65, 2.00),
            "Cr": (0.70, 0.90),
            "Mo": (0.20, 0.30),
            "P": (0.0, 0.04),
            "S": (0.0, 0.04),
        },
        "references": ("SAE J404, Chemical Compositions of SAE Alloy Steels",),
    },
    "AISI H13": {
        "composition_ranges_mass_percent": {
            "C": (0.32, 0.45),
            "Mn": (0.20, 0.50),
            "Si": (0.80, 1.20),
            "Cr": (4.75, 5.50),
            "Mo": (1.10, 1.75),
            "V": (0.80, 1.20),
            "P": (0.0, 0.03),
            "S": (0.0, 0.03),
        },
        "references": ("ASTM A681/A681M, Standard Specification for Tool Steels",),
    },
}


def seed_benchmarks(repository: InMemoryMaterialsRepository) -> int:
    """Insert only public steel composition ranges; never invent properties."""
    for steel_grade, benchmark in PUBLIC_STEELS.items():
        repository.save_composition(
            PUBLIC_BENCHMARK_TENANT,
            steel_grade,
            benchmark["composition_ranges_mass_percent"],
            is_public_benchmark=True,
            metadata={
                "steel_grade": steel_grade,
                "references": benchmark["references"],
                "measured_properties": {},
            },
        )
    return len(PUBLIC_STEELS)
