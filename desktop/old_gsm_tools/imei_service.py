from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from .imei import validate_imei


IMEI_PROPERTIES = {
    "IMEI 1": (
        "persist.radio.imei1",
        "ril.imei1",
        "persist.radio.imei",
        "ril.imei",
    ),
    "IMEI 2": (
        "persist.radio.imei2",
        "persist.radio.imei_2",
        "ril.imei2",
        "gsm.imei2",
    ),
}


@dataclass(frozen=True)
class ImeiSlotInfo:
    slot: str
    value: str
    property_name: str
    valid: bool

    @property
    def status(self) -> str:
        return "Doğrulandı" if self.valid else "Değer bulundu; kontrol toplamı geçersiz"


def read_accessible_imeis(
    read_property: Callable[[str], str],
) -> dict[str, ImeiSlotInfo]:
    """Read only fixed, normally accessible Android properties; never elevate privileges."""
    found: dict[str, ImeiSlotInfo] = {}
    for slot, property_names in IMEI_PROPERTIES.items():
        invalid_candidate: ImeiSlotInfo | None = None
        for property_name in property_names:
            raw_value = read_property(property_name).strip()
            if not raw_value or raw_value in {"unknown", "null", "0"}:
                continue
            validation = validate_imei(raw_value)
            candidate = ImeiSlotInfo(
                slot=slot,
                value=validation.normalized,
                property_name=property_name,
                valid=validation.valid,
            )
            if validation.valid:
                found[slot] = candidate
                break
            if invalid_candidate is None:
                invalid_candidate = candidate
        else:
            if invalid_candidate:
                found[slot] = invalid_candidate
    return found


def identify_chipset(platform_value: str) -> str:
    value = platform_value.strip().lower()
    if value.startswith(("mt", "mediatek")):
        return "MediaTek"
    if value.startswith(("qcom", "msm", "sdm", "sm")):
        return "Qualcomm"
    if value.startswith(("ums", "unisoc", "spd", "sc")):
        return "Unisoc"
    return "Bilinmiyor"


def compare_imei(expected: str, actual: str) -> bool:
    expected_validation = validate_imei(expected)
    actual_validation = validate_imei(actual)
    return (
        expected_validation.valid
        and actual_validation.valid
        and expected_validation.normalized == actual_validation.normalized
    )


def mask_imei(value: str) -> str:
    if len(value) < 4:
        return "••••"
    return f"•••••••••••{value[-4:]}"
