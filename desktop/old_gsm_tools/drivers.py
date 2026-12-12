from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class DriverSource:
    key: str
    name: str
    categories: tuple[str, ...]
    official_url: str
    notes: str


DRIVER_SOURCES = (
    DriverSource(
        "android",
        "Android ADB / Fastboot",
        ("Tüm Android",),
        "https://developer.android.com/studio/run/win-usb",
        "ADB ve Fastboot bağlantıları için Google Android USB sürücüsü.",
    ),
    DriverSource(
        "mediatek",
        "MediaTek Preloader / VCOM",
        ("MediaTek", "Infinix", "Tecno", "itel"),
        "https://www.mediatek.com/support",
        "Cihazı Preloader veya VCOM modunda tanımak için üretici sürücüsü.",
    ),
    DriverSource(
        "qualcomm",
        "Qualcomm USB / QDLoader",
        ("Qualcomm", "Xiaomi", "OPPO", "Realme", "Vivo"),
        "https://developer.qualcomm.com/software",
        "QDLoader ve Qualcomm seri bağlantı modları için resmi araç paketi.",
    ),
    DriverSource(
        "unisoc",
        "Unisoc / SPD USB",
        ("Unisoc", "SPD"),
        "https://www.unisoc.com/",
        "SPD tanılama ve flash bağlantıları için üretici sürücüsü.",
    ),
    DriverSource(
        "samsung",
        "Samsung USB Driver",
        ("Samsung",),
        "https://developer.samsung.com/android-usb-driver",
        "Samsung Android, ADB ve servis bağlantıları için resmi sürücü.",
    ),
    DriverSource(
        "huawei",
        "Huawei / Honor USB Driver",
        ("Huawei", "Honor"),
        "https://consumer.huawei.com/en/support/",
        "HiSuite ve Android USB bağlantıları için resmi destek paketi.",
    ),
    DriverSource(
        "xiaomi",
        "Xiaomi USB / MiFlash",
        ("Xiaomi", "Redmi", "POCO"),
        "https://www.miui.com/download.html",
        "Fastboot, EDL ve MiFlash işlemleri için resmi Xiaomi araç paketi.",
    ),
    DriverSource(
        "oppo",
        "OPPO / Realme USB",
        ("OPPO", "Realme", "OnePlus"),
        "https://support.oppo.com/",
        "Resmi servis/USB araçlarıyla uyumlu sürücü paketi.",
    ),
    DriverSource(
        "vivo",
        "Vivo USB",
        ("Vivo",),
        "https://www.vivo.com/en/support",
        "Vivo resmi destek aracındaki USB sürücüsü.",
    ),
)


def validate_inf_file(path: str) -> Path:
    inf_path = Path(path)
    if not inf_path.is_file():
        raise FileNotFoundError(f"Sürücü dosyası bulunamadı: {path}")
    if inf_path.suffix.lower() != ".inf":
        raise ValueError("Yalnızca Windows .inf sürücü dosyası seçilebilir.")
    return inf_path
