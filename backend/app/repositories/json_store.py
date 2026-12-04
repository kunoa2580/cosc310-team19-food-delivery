import json
import os
from pathlib import Path
from threading import RLock

# Keep each workflow's reads and writes together in the single backend process.
data_lock = RLock()


class JsonStore:
    """Reads and writes one JSON file that holds a list of records."""

    def __init__(self, filename: str, data_path: str | Path | None = None):
        self.filename = filename
        self.data_path = data_path

    def path(self) -> Path:
        if self.data_path is not None:
            return Path(self.data_path)
        data_dir = os.getenv("COSC310_DATA_DIR", os.getenv("DATA_DIR", "data"))
        return Path(data_dir) / self.filename

    def load(self) -> list[dict]:
        with data_lock:
            path = self.path()
            if not path.exists():
                return []
            text = path.read_text(encoding="utf-8")
            if not text.strip():
                # Regression fix: an empty file means no records yet (it used to crash with a 500).
                return []
            return json.loads(text)

    def save(self, records: list[dict]) -> None:
        with data_lock:
            path = self.path()
            path.parent.mkdir(parents=True, exist_ok=True)
            # Atomic write: write a temp file next to the real one, then swap it in.
            # If anything fails before the swap, the old file is left untouched.
            temporary = path.with_suffix(".tmp")
            try:
                with open(temporary, "w", encoding="utf-8") as f:
                    json.dump(records, f, indent=2)
                temporary.replace(path)
            except Exception:
                temporary.unlink(missing_ok=True)
                raise
