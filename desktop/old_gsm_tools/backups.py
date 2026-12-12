from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path


@dataclass(frozen=True)
class BackupRecord:
    source_path: str
    category: str
    size_bytes: int
    sha256: str
    recorded_at: str


def default_catalog_path() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return root / "OLD GSM Tools" / "backup-catalog.json"


def record_backup(
    source_path: str,
    category: str,
    catalog_path: str | Path | None = None,
) -> BackupRecord:
    source = Path(source_path)
    if not source.is_file():
        raise FileNotFoundError(f"Yedek dosyası bulunamadı: {source_path}")
    if not category.strip():
        raise ValueError("Yedek türü seçilmelidir.")

    digest = hashlib.sha256()
    with source.open("rb") as backup_file:
        for chunk in iter(lambda: backup_file.read(1024 * 1024), b""):
            digest.update(chunk)

    record = BackupRecord(
        source_path=str(source.resolve()),
        category=category.strip(),
        size_bytes=source.stat().st_size,
        sha256=digest.hexdigest(),
        recorded_at=datetime.now(timezone.utc).isoformat(),
    )
    manifest_path = Path(catalog_path) if catalog_path else default_catalog_path()
    manifest_path.parent.mkdir(parents=True, exist_ok=True)

    records: list[dict[str, object]] = []
    if manifest_path.exists():
        loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
        if not isinstance(loaded, list):
            raise ValueError("Yedek kataloğu biçimi geçersiz.")
        records = loaded
    records.append(asdict(record))

    temporary_path = manifest_path.with_suffix(manifest_path.suffix + ".tmp")
    temporary_path.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    temporary_path.replace(manifest_path)
    return record


def load_backups(catalog_path: str | Path | None = None) -> list[BackupRecord]:
    manifest_path = Path(catalog_path) if catalog_path else default_catalog_path()
    if not manifest_path.exists():
        return []
    loaded = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not isinstance(loaded, list):
        raise ValueError("Yedek kataloğu biçimi geçersiz.")
    try:
        return [BackupRecord(**entry) for entry in loaded]
    except (TypeError, KeyError) as error:
        raise ValueError("Yedek kataloğunda geçersiz kayıt var.") from error
