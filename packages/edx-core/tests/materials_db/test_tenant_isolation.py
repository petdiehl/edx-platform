"""Tenant isolation and public steel benchmark seeding."""

import pytest

from edx_core.contracts.schemas import (
    ChemicalComposition,
    ExperimentalTest,
    HeatRecord,
    ThermalCondition,
)
from edx_core.materials_db.repository import (
    InMemoryHeatRepository,
    InMemoryMaterialsRepository,
    JsonHeatRepository,
)
from edx_core.materials_db.seed_benchmarks import (
    PUBLIC_BENCHMARK_TENANT,
    PUBLIC_STEELS,
    seed_benchmarks,
)


def _record(
    tenant_id: str, heat_id: str, *, is_public_benchmark: bool = False
) -> HeatRecord:
    return HeatRecord(
        tenant_id=tenant_id,
        heat_id=heat_id,
        furnace_id="furnace-1",
        composition=ChemicalComposition(C=0.45),
        thermal_condition=ThermalCondition(temperature_k=900.0),
        source="test fixture",
        is_public_benchmark=is_public_benchmark,
    )


def test_heat_repository_requires_owner_or_explicit_public_access(tmp_path) -> None:
    for repository in (
        InMemoryHeatRepository(),
        JsonHeatRepository(tmp_path / "heats.json"),
    ):
        repository.save(_record("tenant-a", "private-heat"))
        with pytest.raises(KeyError):
            repository.get("tenant-b", "private-heat")
        with pytest.raises(KeyError):
            repository.get(
                "tenant-b", "private-heat", allow_public_benchmark=True
            )

        repository.save(_record("tenant-a", "public-heat", is_public_benchmark=True))
        with pytest.raises(KeyError):
            repository.get("tenant-b", "public-heat")
        assert repository.get(
            "tenant-b", "public-heat", allow_public_benchmark=True
        ).is_public_benchmark
        repository.save(_record("tenant-a", "duplicate-public", is_public_benchmark=True))
        repository.save(_record("tenant-c", "duplicate-public", is_public_benchmark=True))
        with pytest.raises(ValueError, match="ambiguous"):
            repository.get(
                "tenant-b", "duplicate-public", allow_public_benchmark=True
            )


def test_material_composition_and_experiment_isolation() -> None:
    repository = InMemoryMaterialsRepository()
    private_composition = ChemicalComposition(C=0.45)
    repository.save_composition("tenant-a", "private-grade", private_composition)
    with pytest.raises(KeyError):
        repository.get_composition("tenant-b", "private-grade")
    with pytest.raises(KeyError):
        repository.get_composition(
            "tenant-b", "private-grade", allow_public_benchmark=True
        )

    public_ranges = {"C": (0.4, 0.5)}
    repository.save_composition(
        "tenant-a",
        "public-grade",
        public_ranges,
        is_public_benchmark=True,
        metadata={"measured_properties": {"hardness_hv": None}},
    )
    assert repository.get_composition(
        "tenant-b", "public-grade", allow_public_benchmark=True
    ) == public_ranges
    assert repository.get_material_property(
        "tenant-b",
        "public-grade",
        "hardness_hv",
        allow_public_benchmark=True,
    ) is None

    private_test = ExperimentalTest(
        tenant_id="tenant-a",
        test_id="test-1",
        heat_id="heat-1",
        furnace_id="furnace-1",
        test_type="hardness",
        result_value=220.0,
        result_unit="HV",
    )
    repository.save_experimental_test(private_test)
    with pytest.raises(KeyError):
        repository.get_experimental_test("tenant-b", "test-1")

    public_test = private_test.model_copy(
        update={
            "tenant_id": "tenant-a",
            "test_id": "public-test",
            "is_public_benchmark": True,
        }
    )
    repository.save_experimental_test(public_test)
    with pytest.raises(KeyError):
        repository.get_experimental_test("tenant-b", "public-test")
    assert repository.get_experimental_test(
        "tenant-b", "public-test", allow_public_benchmark=True
    ) == public_test


def test_general_repository_heat_access_and_ambiguous_public_records() -> None:
    repository = InMemoryMaterialsRepository()
    private_heat = _record("tenant-a", "private-heat")
    repository.save_heat(private_heat)
    assert repository.get_heat("tenant-a", "private-heat") == private_heat
    with pytest.raises(KeyError):
        repository.get_heat("tenant-b", "private-heat")

    public_heat = _record("tenant-a", "public-heat", is_public_benchmark=True)
    repository.save_heat(public_heat)
    assert repository.get_heat(
        "tenant-b", "public-heat", allow_public_benchmark=True
    ) == public_heat

    repository.save_composition(
        "tenant-a", "ambiguous", {"C": (0.4, 0.5)}, is_public_benchmark=True
    )
    repository.save_composition(
        "tenant-c", "ambiguous", {"C": (0.3, 0.4)}, is_public_benchmark=True
    )
    with pytest.raises(ValueError, match="ambiguous"):
        repository.get_composition("tenant-b", "ambiguous", allow_public_benchmark=True)

    repository.save_heat(_record("tenant-c", "duplicate-public", is_public_benchmark=True))
    repository.save_heat(_record("tenant-d", "duplicate-public", is_public_benchmark=True))
    with pytest.raises(ValueError, match="ambiguous"):
        repository.get_heat(
            "tenant-b", "duplicate-public", allow_public_benchmark=True
        )

    test_record = ExperimentalTest(
        tenant_id="tenant-a",
        test_id="duplicate-test",
        heat_id="heat-a",
        furnace_id="furnace-a",
        test_type="hardness",
        result_value=None,
        result_unit="HV",
        is_public_benchmark=True,
    )
    repository.save_experimental_test(test_record)
    repository.save_experimental_test(
        test_record.model_copy(update={"tenant_id": "tenant-c"})
    )
    with pytest.raises(ValueError, match="ambiguous"):
        repository.get_experimental_test(
            "tenant-b", "duplicate-test", allow_public_benchmark=True
        )


def test_public_benchmark_seed_contains_only_four_reference_steels() -> None:
    repository = InMemoryMaterialsRepository()

    assert seed_benchmarks(repository) == 4
    assert set(PUBLIC_STEELS) == {
        "AISI 1045",
        "AISI 4140",
        "AISI 4340",
        "AISI H13",
    }
    for grade in PUBLIC_STEELS:
        ranges = repository.get_composition(
            "tenant-c", grade, allow_public_benchmark=True
        )
        metadata = repository.get_material_metadata(
            "tenant-c", grade, allow_public_benchmark=True
        )
        assert ranges
        assert metadata["references"]
        assert repository.get_material_property(
            "tenant-c", grade, "hardness_hv", allow_public_benchmark=True
        ) is None
    with pytest.raises(KeyError):
        repository.get_composition(PUBLIC_BENCHMARK_TENANT, "AISI 9999")
