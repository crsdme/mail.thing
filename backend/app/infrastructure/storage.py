from pathlib import Path
import shutil
from typing import BinaryIO
import uuid


class FileStorage:
    """Handles storing and removing uploaded raw files on disk."""

    def __init__(self, uploads_dir: Path) -> None:
        self.uploads_dir = uploads_dir
        self.uploads_dir.mkdir(parents=True, exist_ok=True)

    def save_stream(self, original_filename: str, stream: BinaryIO) -> tuple[Path, int]:
        ext = Path(original_filename).suffix.lower()
        stored_name = f"{uuid.uuid4().hex}{ext}"
        target_path = self.uploads_dir / stored_name
        with target_path.open("wb") as out:
            shutil.copyfileobj(stream, out, length=1024 * 1024)
        return target_path, target_path.stat().st_size

    def delete(self, stored_path: str) -> None:
        path = Path(stored_path)
        if path.exists():
            path.unlink()
