from abc import ABC, abstractmethod
from pathlib import Path
from typing import Iterator

from app.domain.models import FileInspectionResult


class BaseFileParser(ABC):
    """Strategy interface for tabular data file parsers (CSV, future XLSX/SQL)."""

    supported_extensions: tuple[str, ...] = ()

    @abstractmethod
    def inspect(
        self,
        file_path: Path,
        preview_limit: int = 10,
        encoding: str | None = None,
        delimiter: str | None = None,
    ) -> FileInspectionResult:
        """Read headers, sample rows, detect metadata, and suggest column mappings."""

    @abstractmethod
    def iter_rows(
        self,
        file_path: Path,
        encoding: str = "utf-8",
        delimiter: str = ",",
    ) -> Iterator[list[str]]:
        """Stream data rows (excluding header) with minimal memory footprint."""
