from .base import Capability, VendorPlugin


PLUGINS = (
    VendorPlugin(
        "mediatek",
        "MediaTek",
        (
            Capability.DEVICE_INFO,
            Capability.DIAGNOSTICS,
            Capability.FIRMWARE_INFO,
            Capability.PARTITION_BACKUP,
            Capability.QCN_BACKUP,
        ),
        "Özel servis araçları eklenmeden salt okunur tanılama ve desteklenen yedekleme yapılır.",
    ),
    VendorPlugin(
        "qualcomm",
        "Qualcomm",
        (
            Capability.DEVICE_INFO,
            Capability.DIAGNOSTICS,
            Capability.BOOTLOADER_INFO,
            Capability.PARTITION_BACKUP,
            Capability.QCN_BACKUP,
        ),
        "EDL işlemleri yalnızca üretici tarafından onaylanan, lisanslı araçlarla yapılmalıdır.",
    ),
    VendorPlugin(
        "samsung",
        "Samsung",
        (
            Capability.DEVICE_INFO,
            Capability.DIAGNOSTICS,
            Capability.FIRMWARE_INFO,
            Capability.OFFICIAL_RECOVERY,
        ),
        "Resmi Odin/Smart Switch akışlarıyla uyumlu eklenti noktası sağlar.",
    ),
    VendorPlugin(
        "huawei",
        "Huawei",
        (
            Capability.DEVICE_INFO,
            Capability.DIAGNOSTICS,
            Capability.FIRMWARE_INFO,
            Capability.OFFICIAL_ACCOUNT_RECOVERY,
        ),
        "Cihaz sahibi doğrulaması gerektiren resmi servis akışları için hazırlanmıştır.",
    ),
    VendorPlugin(
        "xiaomi",
        "Xiaomi",
        (
            Capability.DEVICE_INFO,
            Capability.DIAGNOSTICS,
            Capability.BOOTLOADER_INFO,
            Capability.OFFICIAL_RECOVERY,
        ),
        "Bootloader işlemleri yalnızca resmi hesap ve bekleme süresi şartlarını izler.",
    ),
    VendorPlugin(
        "unisoc",
        "Unisoc",
        (
            Capability.DEVICE_INFO,
            Capability.DIAGNOSTICS,
            Capability.FIRMWARE_INFO,
            Capability.PARTITION_BACKUP,
        ),
        "Üretici tarafından onaylanan servis araçlarıyla desteklenen işlemler yapılır.",
    ),
    VendorPlugin(
        "android-brands",
        "Xiaomi / Samsung / Huawei / Honor / OPPO / Realme / Vivo / Infinix / Tecno / itel",
        (
            Capability.DEVICE_INFO,
            Capability.DIAGNOSTICS,
            Capability.FIRMWARE_INFO,
            Capability.OFFICIAL_RECOVERY,
            Capability.APPLICATION_INVENTORY,
            Capability.SECURITY_INVENTORY,
        ),
        "Model, Android sürümü ve güvenlik yamasıyla destek matrisi belirlenir.",
    ),
)
