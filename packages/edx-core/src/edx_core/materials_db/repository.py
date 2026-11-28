"""Memory and JSON repositories with explicit tenant isolation."""

import json
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from edx_core.contracts.schemas import HeatRecord


class HeatRepository(ABC):
    """Storage interface for traceable heat records."""

    @abstractmethod
    def save(self, record: HeatRecord) -> None:
        """Persist one heat record."""

    @abstractmethod
    def get(self, tenant_id: str, heat_id: str) -> HeatRecord:
        """Retrieve one heat record only within its tenant scope."""


class InMemoryHeatRepository(HeatRepository):
    """Simple in-memory implementation segregated by tenant identifier."""

    def __init__(self) -> None:
        """Initialize an empty tenant-scoped record store."""
        self._records: dict[tuple[str, str], HeatRecord] = {}

    def save(self, record: HeatRecord) -> None:
        """Store a validated heat record under its tenant and heat identifiers."""
        self._records[(record.tenant_id, record.heat_id)] = record

    def get(self, tenant_id: str, heat_id: str) -> HeatRecord:
        """Return a tenant-owned record or raise KeyError when unavailable."""
        return self._records[(tenant_id, heat_id)]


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

    def get(self, tenant_id: str, heat_id: str) -> HeatRecord:
        """Retrieve a matching record only if both tenant and heat IDs match."""
        for record in self._read():
            if record["tenant_id"] == tenant_id and record["heat_id"] == heat_id:
                return HeatRecord.model_validate(record)
        raise KeyError((tenant_id, heat_id))
