from pathlib import Path

from app.domain.exceptions import UnsupportedFileFormatError
from app.infrastructure.parsers.base import BaseFileParser
from app.infrastructure.parsers.csv_parser import CsvFileParser


class ParserRegistry:
    """Registry mapping file extensions to parser strategies.

    Future formats (.xlsx, .sql) can be registered here without changing services.
    """

    def __init__(self) -> None:
        self._parsers: dict[str, BaseFileParser] = {}
        self.register(CsvFileParser())

    def register(self, parser: BaseFileParser) -> None:
        for ext in parser.supported_extensions:
            self._parsers[ext.lower()] = parser

    def get_parser(self, filename: str) -> BaseFileParser:
        ext = Path(filename).suffix.lower()
        parser = self._parsers.get(ext)
        if not parser:
            raise UnsupportedFileFormatError(ext or "(без расширения)")
        return parser

    @property
    def supported_extensions(self) -> list[str]:
        return sorted(self._parsers.keys())


parser_registry = ParserRegistry()
