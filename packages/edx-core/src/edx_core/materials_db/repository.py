"""Memory and JSON repositories with explicit tenant isolation."""

import json
from abc import ABC, abstractmethod
from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from edx_core.contracts.schemas import (
    ChemicalComposition,
    ExperimentalTest,
    HeatRecord,
)

@dataclass(frozen=True)
class _StoredValue:
    value: Any
    is_public_benchmark: bool
    metadata: dict[str, Any]


def _lookup(
    records: dict[tuple[str, str], _StoredValue],
    tenant_id: str,
    record_id: str,
    allow_public_benchmark: bool,
) -> _StoredValue:
    """Return a tenant-owned record, or an explicitly authorized public record."""
    owned = records.get((tenant_id, record_id))
    if owned is not None:
        return owned
    if allow_public_benchmark:
        public_records = [
            record
            for (owner, identifier), record in records.items()
            if (
                owner != tenant_id
                and identifier == record_id
                and record.is_public_benchmark
            )
        ]
        if len(public_records) == 1:
            return public_records[0]
        if len(public_records) > 1:
            raise ValueError(f"Public benchmark identifier {record_id!r} is ambiguous")
    raise KeyError((tenant_id, record_id))


class HeatRepository(ABC):
    """Storage interface for traceable heat records."""

    @abstractmethod
    def save(self, record: HeatRecord) -> None:
        """Persist one heat record."""

    @abstractmethod
    def get(
        self,
        tenant_id: str,
        heat_id: str,
        *,
        allow_public_benchmark: bool = False,
    ) -> HeatRecord:
        """Retrieve a tenant-owned record, optionally allowing public benchmarks."""


class InMemoryHeatRepository(HeatRepository):
    """Simple in-memory implementation segregated by tenant identifier."""

    def __init__(self) -> None:
        """Initialize an empty tenant-scoped record store."""
        self._records: dict[tuple[str, str], HeatRecord] = {}

    def save(self, record: HeatRecord) -> None:
        """Store a validated heat record under its tenant and heat identifiers."""
        self._records[(record.tenant_id, record.heat_id)] = deepcopy(record)

    def get(
        self,
        tenant_id: str,
        heat_id: str,
        *,
        allow_public_benchmark: bool = False,
    ) -> HeatRecord:
        """Return a tenant-owned record or raise KeyError when unavailable."""
        record = self._records.get((tenant_id, heat_id))
        if record is not None:
            return deepcopy(record)
        if allow_public_benchmark:
            matches = [
                value
                for (owner, identifier), value in self._records.items()
                if (
                    owner != tenant_id
                    and identifier == heat_id
                    and value.is_public_benchmark
                )
            ]
            if len(matches) == 1:
                return deepcopy(matches[0])
            if len(matches) > 1:
                raise ValueError(f"Public heat identifier {heat_id!r} is ambiguous")
        raise KeyError((tenant_id, heat_id))


class JsonHeatRepository(HeatRepository):
    """JSON-file implementation that filters every query by tenant identifier."""

    def __init__(self, path: str | Path) -> None:
        """Initialize the repository at a JSON document path."""
        self.path = Path(path)

    def _read(self) -> list[dict[str, Any]]:
        """Read the current JSON records, treating a missing file as an empty store."""
        if not self.path.exists():
            return []
        with self.path.open(encoding="utf-8") as repository_file:
            records = json.load(repository_file)
        if not isinstance(records, list):
            raise ValueError(f"Repository at {self.path} must contain a JSON list")
        return records

    def save(self, record: HeatRecord) -> None:
        """Persist or replace a record identified by (tenant_id, heat_id)."""
        records = self._read()
        serialized = record.model_dump(mode="json")
        records = [
            existing
            for existing in records
            if (existing["tenant_id"], existing["heat_id"])
            != (record.tenant_id, record.heat_id)
        ]
        records.append(serialized)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("w", encoding="utf-8") as repository_file:
            json.dump(records, repository_file, indent=2, ensure_ascii=False)
            repository_file.write("\n")

    def get(
        self,
        tenant_id: str,
        heat_id: str,
        *,
        allow_public_benchmark: bool = False,
    ) -> HeatRecord:
        """Retrieve a matching record only if both tenant and heat IDs match."""
        records = self._read()
        for record in records:
            if record["tenant_id"] == tenant_id and record["heat_id"] == heat_id:
                return HeatRecord.model_validate(record)
        if allow_public_benchmark:
            matches = [
                record
                for record in records
                if (
                    record["tenant_id"] != tenant_id
                    and record["heat_id"] == heat_id
                    and record.get("is_public_benchmark", False)
                )
            ]
            if len(matches) == 1:
                return HeatRecord.model_validate(matches[0])
            if len(matches) > 1:
                raise ValueError(f"Public heat identifier {heat_id!r} is ambiguous")
        raise KeyError((tenant_id, heat_id))


class InMemoryMaterialsRepository:
    """In-memory tenant-scoped store for heats, compositions, and experiments."""

    def __init__(self) -> None:
        self._heats: dict[tuple[str, str], HeatRecord] = {}
        self._compositions: dict[tuple[str, str], _StoredValue] = {}
        self._experimental_tests: dict[tuple[str, str], ExperimentalTest] = {}

    def save_heat(self, record: HeatRecord) -> None:
        """Save a heat record under its tenant and heat identifiers."""
        self._heats[(record.tenant_id, record.heat_id)] = deepcopy(record)

    def get_heat(
        self,
        tenant_id: str,
        heat_id: str,
        *,
        allow_public_benchmark: bool = False,
    ) -> HeatRecord:
        """Retrieve a private heat only for its owner or a public heat by opt-in."""
        record = self._heats.get((tenant_id, heat_id))
        if record is not None:
            return deepcopy(record)
        if allow_public_benchmark:
            matches = [
                value
                for (owner, identifier), value in self._heats.items()
                if (
                    owner != tenant_id
                    and identifier == heat_id
                    and value.is_public_benchmark
                )
            ]
            if len(matches) == 1:
                return deepcopy(matches[0])
            if len(matches) > 1:
                raise ValueError(f"Public heat identifier {heat_id!r} is ambiguous")
        raise KeyError((tenant_id, heat_id))

    def save_composition(
        self,
        tenant_id: str,
        material_id: str,
        composition: ChemicalComposition | dict[str, Any],
        *,
        is_public_benchmark: bool = False,
        metadata: dict[str, Any] | None = None,
    ) -> None:
        """Save a composition and metadata with explicit benchmark visibility."""
        key = (tenant_id, material_id)
        self._compositions[key] = _StoredValue(
            deepcopy(composition), is_public_benchmark, deepcopy(metadata or {})
        )

    def get_composition(
        self,
        tenant_id: str,
        material_id: str,
        *,
        allow_public_benchmark: bool = False,
    ) -> ChemicalComposition | dict[str, Any]:
        """Retrieve a composition using tenant checks and explicit public opt-in."""
        return deepcopy(
            _lookup(
                self._compositions, tenant_id, material_id, allow_public_benchmark
            ).value
        )

    def get_material_metadata(
        self,
        tenant_id: str,
        material_id: str,
        *,
        allow_public_benchmark: bool = False,
    ) -> dict[str, Any]:
        """Retrieve metadata through the same visibility policy as compositions."""
        return deepcopy(
            _lookup(
                self._compositions, tenant_id, material_id, allow_public_benchmark
            ).metadata
        )

    def get_material_property(
        self,
        tenant_id: str,
        material_id: str,
        property_name: str,
        *,
        allow_public_benchmark: bool = False,
    ) -> float | None:
        """Return a measured property, or None when no measurement is recorded."""
        metadata = self.get_material_metadata(
            tenant_id,
            material_id,
            allow_public_benchmark=allow_public_benchmark,
        )
        return metadata.get("measured_properties", {}).get(property_name)

    def save_experimental_test(self, record: ExperimentalTest) -> None:
        """Save a test result under its tenant and test identifiers."""
        self._experimental_tests[(record.tenant_id, record.test_id)] = record

    def get_experimental_test(
        self,
        tenant_id: str,
        test_id: str,
        *,
        allow_public_benchmark: bool = False,
    ) -> ExperimentalTest:
        """Retrieve a test result only by owner or explicit public opt-in."""
        record = self._experimental_tests.get((tenant_id, test_id))
        if record is not None:
            return record
        if allow_public_benchmark:
            matches = [
                value
                for (owner, identifier), value in self._experimental_tests.items()
                if (
                    owner != tenant_id
                    and identifier == test_id
                    and value.is_public_benchmark
                )
            ]
            if len(matches) == 1:
                return matches[0]
            if len(matches) > 1:
                raise ValueError(f"Public test identifier {test_id!r} is ambiguous")
        raise KeyError((tenant_id, test_id))
