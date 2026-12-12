from dataclasses import dataclass


@dataclass(frozen=True)
class RecoveryResource:
    name: str
    url: str
    purpose: str


RECOVERY_RESOURCES = (
    RecoveryResource(
        "Google Hesap Kurtarma",
        "https://accounts.google.com/signin/recovery",
        "Google hesabı ve cihaz sahibi tarafından yürütülen resmi kurtarma.",
    ),
    RecoveryResource(
        "Android Yardım",
        "https://support.google.com/android/",
        "Android cihaz sıfırlama ve hesap desteği.",
    ),
    RecoveryResource(
        "Samsung Destek",
        "https://www.samsung.com/us/support/",
        "Samsung resmi destek ve Smart Switch kaynakları.",
    ),
    RecoveryResource(
        "Xiaomi Destek",
        "https://www.mi.com/global/support/",
        "Xiaomi resmi hesap ve cihaz destek kaynakları.",
    ),
    RecoveryResource(
        "Huawei / Honor Destek",
        "https://consumer.huawei.com/en/support/",
        "Huawei ve Honor resmi hesap ve cihaz destek kaynakları.",
    ),
    RecoveryResource(
        "OPPO / Realme Destek",
        "https://support.oppo.com/",
        "OPPO ve Realme resmi cihaz destek kaynakları.",
    ),
    RecoveryResource(
        "Vivo Destek",
        "https://www.vivo.com/en/support",
        "Vivo resmi cihaz ve hesap destek kaynakları.",
    ),
)
