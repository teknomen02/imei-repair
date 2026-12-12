from dataclasses import dataclass
from enum import Enum


class Capability(Enum):
    DEVICE_INFO = "Cihaz bilgisi"
    DIAGNOSTICS = "Tanılama"
    BOOTLOADER_INFO = "Bootloader bilgisi"
    FIRMWARE_INFO = "Firmware bilgisi"
    AUTHORIZED_FLASH = "Yetkili firmware yükleme"
    IMEI_VALIDATION = "IMEI doğrulama"
    OFFICIAL_ACCOUNT_RECOVERY = "Resmi hesap kurtarma"
    PARTITION_BACKUP = "Bölüm yedeği bütünlük kaydı"
    OFFICIAL_RECOVERY = "Resmi kurtarma yükleme"
    ROOT_STATUS = "Root durumu kontrolü"
    QCN_BACKUP = "QCN yedek bütünlük kaydı"
    APPLICATION_INVENTORY = "Uygulama envanteri"
    SECURITY_INVENTORY = "Güvenlik envanteri"


@dataclass(frozen=True)
class VendorPlugin:
    key: str
    name: str
    capabilities: tuple[Capability, ...]
    notes: str
