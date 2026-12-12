from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import threading


_history_lock = threading.Lock()


@dataclass(frozen=True)
class OperationEvent:
    timestamp: str
    operation: str
    result: str


def history_path() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local"))
    else:
        root = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
    return root / "OLD GSM Tools" / "operation-history.json"


def record_operation(operation: str, result: str) -> OperationEvent:
    event = OperationEvent(
        timestamp=datetime.now(timezone.utc).isoformat(),
        operation=operation,
        result=result,
    )
    path = history_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with _history_lock:
        events: list[dict[str, str]] = []
        if path.exists():
            loaded = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(loaded, list):
                raise ValueError("İşlem geçmişi dosyasının biçimi geçersiz.")
            events = loaded
        events.append(asdict(event))
        temporary_path = path.with_suffix(path.suffix + ".tmp")
        temporary_path.write_text(
            json.dumps(events[-500:], ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary_path.replace(path)
    return event


def load_history() -> list[OperationEvent]:
    path = history_path()
    if not path.exists():
        return []
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, list):
        raise ValueError("İşlem geçmişi dosyasının biçimi geçersiz.")
    try:
        return [OperationEvent(**entry) for entry in loaded]
    except (TypeError, KeyError) as error:
        raise ValueError("İşlem geçmişinde geçersiz kayıt var.") from error
