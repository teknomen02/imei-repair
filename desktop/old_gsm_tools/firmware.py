from dataclasses import dataclass
import hashlib
from pathlib import Path
from zipfile import BadZipFile, ZipFile


@dataclass(frozen=True)
class FirmwareInspection:
    path: str
    format: str
    size_bytes: int
    sha256: str
    entries: tuple[str, ...]
    warnings: tuple[str, ...]


def inspect_firmware(path: str) -> FirmwareInspection:
    firmware_path = Path(path)
    if not firmware_path.is_file():
        raise FileNotFoundError(f"Firmware dosyası bulunamadı: {path}")

    suffix = firmware_path.suffix.lower()
    entries: tuple[str, ...] = ()
    warnings: list[str] = []
    digest = hashlib.sha256()
    with firmware_path.open("rb") as firmware_file:
        for chunk in iter(lambda: firmware_file.read(1024 * 1024), b""):
            digest.update(chunk)
    sha256 = digest.hexdigest()

    if suffix == ".zip":
        try:
            with ZipFile(firmware_path) as archive:
                entries = tuple(info.filename for info in archive.infolist()[:20])
        except BadZipFile as error:
            raise ValueError("Seçilen ZIP dosyası geçerli bir arşiv değil.") from error
        if not any(name.lower().endswith((".img", ".bin", ".xml", ".mbn")) for name in entries):
            warnings.append("Paket içinde tanınan firmware bileşeni bulunamadı.")
        format_name = "ZIP / üretici paketi"
    elif suffix in {".img", ".bin"}:
        format_name = "Ham bölüm görüntüsü"
        if firmware_path.stat().st_size < 1024:
            warnings.append("Dosya beklenenden çok küçük; bütünlük kontrolü gerekir.")
    elif suffix in {".pac", ".app"}:
        format_name = "Üretici paket biçimi"
    else:
        format_name = "Bilinmeyen biçim"
        warnings.append("Biçim destek matrisiyle doğrulanmalıdır.")

    return FirmwareInspection(
        path=str(firmware_path),
        format=format_name,
        size_bytes=firmware_path.stat().st_size,
        sha256=sha256,
        entries=entries,
        warnings=tuple(warnings),
    )
