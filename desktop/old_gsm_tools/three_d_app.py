from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from queue import Empty, Queue
import os
import sys
import webbrowser

from direct.gui.DirectGui import DGG, DirectButton, DirectEntry, DirectFrame
from direct.gui.OnscreenText import OnscreenText
from direct.showbase.ShowBase import ShowBase
from panda3d.core import (
    AmbientLight,
    ClockObject,
    DirectionalLight,
    TextNode,
    TransparencyAttrib,
    WindowProperties,
    loadPrcFileData,
)

from . import __version__
from .backups import default_catalog_path, load_backups, record_backup
from .commands import CommandRunner, ToolNotFoundError, parse_user_packages
from .drivers import DRIVER_SOURCES, validate_inf_file
from .firmware import inspect_firmware
from .history import history_path, load_history, record_operation
from .imei import validate_imei
from .imei_service import identify_chipset, mask_imei, read_accessible_imeis
from .models import Device, DeviceMode
from .plugins import PLUGINS
from .recovery import RECOVERY_RESOURCES


_NAV_ITEMS = (
    ("home", "Ana Sayfa"),
    ("devices", "Cihaz Bilgileri"),
    ("imei", "IMEI TOOL"),
    ("diagnostics", "Cihaz Tanılama"),
    ("nvram", "NVRAM Yedekleme"),
    ("qcn", "QCN Yönetimi"),
    ("backups", "Yedeklerim"),
    ("history", "İşlem Geçmişi"),
    ("adb", "ADB"),
    ("fastboot", "Fastboot"),
    ("apps", "Uygulamalar"),
    ("drivers", "USB Sürücüleri"),
    ("qualcomm", "Qualcomm Servis"),
    ("mediatek", "MediaTek Servis"),
    ("recovery", "Resmi Kurtarma"),
    ("plugins", "Üretici Modülleri"),
    ("firmware", "Firmware"),
    ("settings", "Ayarlar"),
)

_DIAGNOSTIC_QUERIES = (
    ("Üretici", ("getprop", "ro.product.manufacturer")),
    ("Model", ("getprop", "ro.product.model")),
    ("İşlemci platformu", ("getprop", "ro.board.platform")),
    ("Android sürümü", ("getprop", "ro.build.version.release")),
    ("Güvenlik yaması", ("getprop", "ro.build.version.security_patch")),
    ("Baseband", ("getprop", "gsm.version.baseband")),
    ("Pil", ("dumpsys", "battery")),
    ("/data depolama", ("df", "-h", "/data")),
)


class ThreeDToolsApp(ShowBase):
    def __init__(self) -> None:
        loadPrcFileData("", "window-title OLD GSM Tools - 3D Servis Merkezi")
        loadPrcFileData("", "win-size 1440 900")
        loadPrcFileData("", "show-frame-rate-meter false")
        loadPrcFileData("", "audio-library-name null")
        super().__init__()

        self.disableMouse()
        self.setBackgroundColor(0.025, 0.04, 0.07, 1)
        self._set_window_icon()
        self._light_scene()

        self.runner = CommandRunner()
        self.devices: list[Device] = []
        self.selected_serial = ""
        self.user_packages: list[str] = []
        self.backup_category = "QCN"
        self.expected_firmware_hash = ""
        self.last_imeis = {}
        self.reveal_imeis = False
        self.current_page = "home"
        self.page_widgets = []
        self.nav_buttons = {}
        self.output_text = None
        self.status_text = None
        self.action_index = 0
        self.result_queue: Queue[tuple[str, str, object | None, str | None, object | None, bool]] = Queue()
        self.executor = ThreadPoolExecutor(max_workers=2, thread_name_prefix="gsm-tools")

        self._build_3d_scene()
        self._build_shell()
        self.navigate("home")
        self.taskMgr.add(self._drain_results, "gsm-tools-result-queue")
        self.accept("escape", self.close_app)
        self.refresh_devices()

    def _set_window_icon(self) -> None:
        root = Path(getattr(sys, "_MEIPASS", Path(__file__).parents[1]))
        icon_path = root / "assets" / "old_gsm_tools.ico"
        if icon_path.is_file():
            properties = WindowProperties()
            properties.setTitle("OLD GSM Tools - 3D Servis Merkezi")
            properties.setIconFilename(str(icon_path))
            self.win.requestProperties(properties)

    def _light_scene(self) -> None:
        ambient = AmbientLight("gsm-ambient")
        ambient.setColor((0.55, 0.65, 0.82, 1))
        self.render.setLight(self.render.attachNewNode(ambient))

        key_light = DirectionalLight("gsm-key-light")
        key_light.setColor((0.7, 0.9, 1, 1))
        key_node = self.render.attachNewNode(key_light)
        key_node.setHpr(-35, -45, 0)
        self.render.setLight(key_node)

    def _build_3d_scene(self) -> None:
        self.camera.setPos(0, -13, 3.1)
        self.camera.lookAt(0, 0, 0)

        self.phone = self.render.attachNewNode("three-dimensional-device")
        self.phone.setPos(2.35, 1.5, 0.15)
        case = self.loader.loadModel("models/misc/rgbCube")
        case.reparentTo(self.phone)
        case.setScale(0.62, 0.14, 1.05)
        case.setColor(0.12, 0.22, 0.34, 1)
        case.setTwoSided(True)

        screen = self.loader.loadModel("models/misc/rgbCube")
        screen.reparentTo(self.phone)
        screen.setPos(0, -0.145, 0.02)
        screen.setScale(0.54, 0.018, 0.91)
        screen.setColor(0.025, 0.09, 0.14, 1)
        screen.setTwoSided(True)

        sensor = self.loader.loadModel("models/misc/rgbCube")
        sensor.reparentTo(self.phone)
        sensor.setPos(0, -0.17, 0.86)
        sensor.setScale(0.12, 0.012, 0.018)
        sensor.setColor(0.34, 0.89, 0.68, 1)

        self.platform = self.loader.loadModel("models/misc/rgbCube")
        self.platform.reparentTo(self.render)
        self.platform.setPos(2.35, 1.7, -1.12)
        self.platform.setScale(1.05, 0.62, 0.08)
        self.platform.setColor(0.06, 0.12, 0.2, 1)
        self.platform.setTwoSided(True)
        self.taskMgr.add(self._animate_scene, "gsm-tools-3d-animation")

    def _animate_scene(self, task):
        self.phone.setH(self.phone.getH() + ClockObject.getGlobalClock().getDt() * 5)
        return task.cont

    def _build_shell(self) -> None:
        self.sidebar = DirectFrame(
            parent=self.aspect2d,
            frameSize=(-0.48, 0.48, -0.92, 0.92),
            pos=(-1.06, 0, 0),
            frameColor=(0.025, 0.045, 0.075, 0.98),
            relief=DGG.RIDGE,
            borderWidth=(0.008, 0.008),
        )
        self.sidebar.setTransparency(TransparencyAttrib.MAlpha)
        self.shell_widgets = [self.sidebar]

        self.content_panel = DirectFrame(
            parent=self.aspect2d,
            frameSize=(-1.05, 1.05, -0.92, 0.92),
            pos=(0.48, 0, 0),
            frameColor=(0.035, 0.055, 0.085, 0.93),
            relief=DGG.GROOVE,
            borderWidth=(0.008, 0.008),
        )
        self.content_panel.setTransparency(TransparencyAttrib.MAlpha)
        self.shell_widgets.append(self.content_panel)

        self._shell_text("OLD GSM", -1.42, 0.82, 0.04, (0.91, 0.96, 1, 1), True)
        self._shell_text("TOOLS  /  3D SERVICE", -1.42, 0.75, 0.018, (0.32, 0.88, 0.69, 1))

        main_items = _NAV_ITEMS[:8]
        utility_items = _NAV_ITEMS[8:]
        for index, (key, label) in enumerate(main_items):
            self._nav_button(key, label, 0.62 - index * 0.088)
        self._shell_text("SERVİS ARAÇLARI", -1.42, -0.13, 0.017, (0.48, 0.61, 0.75, 1), True)
        for index, (key, label) in enumerate(utility_items):
            self._nav_button(key, label, -0.21 - index * 0.068)

        self.status_text = OnscreenText(
            text="Başlatılıyor...",
            parent=self.aspect2d,
            pos=(-0.48, -0.94),
            scale=0.018,
            align=TextNode.ALeft,
            fg=(0.56, 0.68, 0.8, 1),
            mayChange=True,
        )
        self.shell_widgets.append(self.status_text)

    def _shell_text(self, text: str, x: float, z: float, scale: float, color, bold: bool = False):
        node = OnscreenText(
            text=text,
            parent=self.aspect2d,
            pos=(x, z),
            scale=scale,
            align=TextNode.ALeft,
            fg=color,
            mayChange=True,
            font=self.loader.loadFont("cmss12") if bold else None,
        )
        self.shell_widgets.append(node)
        return node

    def _nav_button(self, key: str, label: str, z: float) -> None:
        button = DirectButton(
            parent=self.aspect2d,
            text=label,
            pos=(-1.06, 0, z),
            scale=1,
            frameSize=(-0.41, 0.41, -0.032, 0.032),
            frameColor=(0.055, 0.09, 0.14, 0.96),
            relief=DGG.RAISED,
            borderWidth=(0.004, 0.004),
            text_scale=0.021,
            text_align=TextNode.ALeft,
            text_pos=(-0.36, -0.009),
            text_fg=(0.82, 0.89, 0.96, 1),
            command=self.navigate,
            extraArgs=[key],
        )
        self.nav_buttons[key] = button
        self.shell_widgets.append(button)

    def _add_text(
        self,
        text: str,
        x: float = -0.43,
        z: float = 0.58,
        scale: float = 0.024,
        color=(0.73, 0.81, 0.9, 1),
        wordwrap: float = 53,
    ):
        node = OnscreenText(
            text=text,
            parent=self.aspect2d,
            pos=(x, z),
            scale=scale,
            align=TextNode.ALeft,
            fg=color,
            wordwrap=wordwrap,
            mayChange=True,
        )
        self.page_widgets.append(node)
        return node

    def _add_button(
        self,
        label: str,
        command,
        x: float,
        z: float,
        width: float = 0.74,
        color=(0.055, 0.13, 0.18, 0.98),
    ):
        button = DirectButton(
            parent=self.aspect2d,
            text=label,
            pos=(x, 0, z),
            frameSize=(-width / 2, width / 2, -0.038, 0.038),
            frameColor=color,
            relief=DGG.RAISED,
            borderWidth=(0.006, 0.006),
            text_scale=0.021,
            text_fg=(0.9, 0.96, 1, 1),
            command=command,
        )
        self.page_widgets.append(button)
        return button

    def _add_action(self, label: str, tool: str, arguments: tuple[str, ...]) -> None:
        row, column = divmod(self.action_index, 2)
        x = -0.05 + column * 0.86
        z = 0.42 - row * 0.095
        self.action_index += 1
        self._add_button(
            label,
            lambda: self.run_selected_command(tool, arguments),
            x,
            z,
            width=0.78,
        )

    def _add_entry(self, label: str, x: float = -0.05, z: float = 0.47, width: int = 34):
        self._add_text(label, x=-0.42, z=z + 0.045, scale=0.019, color=(0.55, 0.69, 0.81, 1))
        entry = DirectEntry(
            parent=self.aspect2d,
            text="",
            pos=(x, 0, z - 0.018),
            scale=0.025,
            width=width,
            numLines=1,
            focus=0,
            frameColor=(0.025, 0.05, 0.08, 1),
            text_fg=(0.92, 0.96, 1, 1),
            cursorKeys=1,
        )
        self.page_widgets.append(entry)
        return entry

    def _add_output(self, text: str = "Hazır. Bir işlem seçin.") -> None:
        panel = DirectFrame(
            parent=self.aspect2d,
            frameSize=(-0.83, 0.83, -0.32, 0.32),
            pos=(0.28, 0, -0.47),
            frameColor=(0.012, 0.024, 0.04, 0.98),
            relief=DGG.GROOVE,
            borderWidth=(0.006, 0.006),
        )
        panel.setTransparency(TransparencyAttrib.MAlpha)
        text_node = OnscreenText(
            text=text,
            parent=self.aspect2d,
            pos=(-0.48, -0.22),
            scale=0.019,
            align=TextNode.ALeft,
            fg=(0.68, 0.81, 0.91, 1),
            wordwrap=70,
            mayChange=True,
        )
        self.page_widgets.extend((panel, text_node))
        self.output_text = text_node

    def _set_output(self, text: str) -> None:
        if self.output_text is not None:
            self.output_text.setText(text[:6500])

    def _set_status(self, text: str) -> None:
        if self.status_text is not None:
            self.status_text.setText(text[:180])

    def _clear_page(self) -> None:
        for widget in reversed(self.page_widgets):
            widget.destroy()
        self.page_widgets.clear()
        self.output_text = None

    def navigate(self, page: str) -> None:
        builders = {
            "home": self._page_home,
            "devices": self._page_devices,
            "imei": self._page_imei,
            "diagnostics": self._page_diagnostics,
            "nvram": lambda: self._page_backups("NV"),
            "qcn": lambda: self._page_backups("QCN"),
            "backups": lambda: self._page_backups(None),
            "history": self._page_history,
            "adb": self._page_adb,
            "fastboot": self._page_fastboot,
            "apps": self._page_apps,
            "drivers": self._page_drivers,
            "qualcomm": lambda: self._page_platform("qualcomm"),
            "mediatek": lambda: self._page_platform("mediatek"),
            "recovery": self._page_recovery,
            "plugins": self._page_plugins,
            "firmware": self._page_firmware,
            "settings": self._page_settings,
        }
        builder = builders.get(page)
        if builder is None:
            return
        self._clear_page()
        self.current_page = page
        self.action_index = 0
        for key, button in self.nav_buttons.items():
            button["frameColor"] = (
                (0.05, 0.24, 0.2, 1) if key == page else (0.055, 0.09, 0.14, 0.96)
            )
        title = dict(_NAV_ITEMS).get(page, "OLD GSM Tools")
        self._add_text(title, x=-0.43, z=0.76, scale=0.038, color=(0.93, 0.97, 1, 1))
        self._add_output()
        builder()

    def _submit(self, title: str, operation, callback=None, *, persist: bool = False) -> None:
        page = self.current_page
        self._set_status(f"{title} çalışıyor...")

        def worker() -> None:
            try:
                value = operation()
            except (OSError, RuntimeError, TimeoutError, ValueError) as error:
                self.result_queue.put((page, title, None, str(error), None, persist))
            else:
                self.result_queue.put((page, title, value, None, callback, persist))

        self.executor.submit(worker)

    def _drain_results(self, task):
        while True:
            try:
                page, title, value, error, callback, persist = self.result_queue.get_nowait()
            except Empty:
                break
            if page != self.current_page and not persist:
                continue
            if error is not None:
                if page == self.current_page:
                    self._set_output(f"{title} başarısız:\n{error}")
                self._set_status("İşlem başarısız")
            elif callback is not None:
                callback(value)
            else:
                self._set_output(str(value))
                self._set_status(f"{title} tamamlandı")
        return task.cont

    def _record(self, operation: str, result: str) -> None:
        try:
            record_operation(operation, result)
        except (OSError, ValueError) as error:
            self._set_status(f"İşlem kaydedilemedi: {error}")

    def _selected_device(self, mode: DeviceMode) -> Device | None:
        return next(
            (
                device
                for device in self.devices
                if device.identifier == self.selected_serial and device.mode is mode
            ),
            None,
        )

    def _require_device(self, mode: DeviceMode) -> Device | None:
        device = self._selected_device(mode)
        if device is None:
            self._set_output(f"Önce Cihaz Bilgileri bölümünden {mode.value} modundaki cihazı seçin.")
        return device

    def refresh_devices(self) -> None:
        def done(value: object) -> None:
            if not isinstance(value, list):
                return
            self.devices = value
            if self.current_page == "devices":
                self.navigate("devices")
                self._set_output(f"{len(self.devices)} cihaz bulundu.")
            if self.current_page == "home":
                self._set_output(f"{len(self.devices)} cihaz bulundu.")
            self._set_status(f"{len(self.devices)} cihaz bulundu")
            self._record("Cihaz tarama", f"{len(self.devices)} cihaz")

        self._submit("ADB / Fastboot taraması", self.runner.list_devices, done, persist=True)

    def run_selected_command(self, tool: str, arguments: tuple[str, ...]) -> None:
        mode = DeviceMode.ADB if tool == "adb" else DeviceMode.FASTBOOT
        device = self._require_device(mode)
        if device is None:
            return

        def done(value: object) -> None:
            result = value
            text = result.stdout or result.stderr or "Komut çıktısı boş."
            text += f"\n\nÇıkış kodu: {result.return_code} • Süre: {result.duration_ms} ms"
            self._set_output(text)
            self._set_status(f"{tool} işlemi tamamlandı")
            self._record(f"{tool} sorgusu", "Tamamlandı" if result.succeeded else "Başarısız")

        self._submit(
            f"{tool} sorgusu",
            lambda: self.runner.run(tool, ("-s", device.identifier, *arguments)),
            done,
        )

    def _page_home(self) -> None:
        self._add_text(
            "Android servis akışları için gerçek zamanlı 3D kontrol merkezi.",
            z=0.62,
            scale=0.023,
        )
        self._add_text(
            f"Bulunan cihaz: {len(self.devices)}   •   Seçili: {self.selected_serial or 'yok'}",
            z=0.53,
            scale=0.022,
            color=(0.34, 0.88, 0.69, 1),
        )
        self._add_button("Cihazları şimdi tara", self.refresh_devices, -0.05, 0.39)
        self._add_button("ADB servis bölümünü aç", lambda: self.navigate("adb"), 0.81, 0.39)
        self._add_text(
            "Güvenlik: IMEI yazma/klonlama, FRP aşma ve bölüm yazma işlemleri desteklenmez.",
            z=0.25,
            color=(0.96, 0.75, 0.32, 1),
        )

    def _page_devices(self) -> None:
        self._add_text("USB ile bağlı cihazları tara ve işlem yapılacak cihazı seç.", z=0.64)
        self._add_button("Cihazları yenile", self.refresh_devices, -0.05, 0.54)
        self._add_button("USB sürücü durumunu denetle", self._check_usb_devices, 0.81, 0.54)
        if not self.devices:
            self._add_text("Bağlı cihaz yok. USB hata ayıklamayı etkinleştirip tekrar tara.", z=0.40)
            return
        for index, device in enumerate(self.devices[:6]):
            selected = "  [SEÇİLİ]" if device.identifier == self.selected_serial else ""
            label = f"{device.mode.value}  •  {device.model or device.product or device.identifier}  •  {device.state}{selected}"
            self._add_button(
                label,
                lambda item=device: self._select_device(item),
                0.38,
                0.40 - index * 0.075,
                width=1.48,
                color=(0.05, 0.2, 0.18, 0.98) if selected else (0.055, 0.13, 0.18, 0.98),
            )

    def _select_device(self, device: Device) -> None:
        self.selected_serial = device.identifier
        self.navigate("devices")
        self._set_status(f"Seçili cihaz: {device.mode.value}")
        self._record("Cihaz seçimi", device.mode.value)

    def _page_adb(self) -> None:
        self._add_text("Seçili ADB cihazı için güvenli sorgular ve temel bağlantı işlemleri.", z=0.64)
        for label, args in (
            ("Bağlantı durumu", ("get-state",)),
            ("Üretici", ("shell", "getprop", "ro.product.manufacturer")),
            ("Model", ("shell", "getprop", "ro.product.model")),
            ("Android sürümü", ("shell", "getprop", "ro.build.version.release")),
            ("Güvenlik yaması", ("shell", "getprop", "ro.build.version.security_patch")),
            ("Pil durumu", ("shell", "dumpsys", "battery")),
            ("/data depolama", ("shell", "df", "-h", "/data")),
            ("Yeniden başlat", ("reboot",)),
            ("Bootloader'a yeniden başlat", ("reboot", "bootloader")),
        ):
            self._add_action(label, "adb", args)

    def _page_fastboot(self) -> None:
        self._add_text("Fastboot sorguları salt okunurdur; bölüm yazma işlemi sunulmaz.", z=0.64)
        for variable in ("product", "current-slot", "unlocked", "is-userspace", "version-bootloader"):
            self._add_action(f"{variable} bilgisini oku", "fastboot", ("getvar", variable))

    def _page_diagnostics(self) -> None:
        self._add_text("Seçili ADB cihazından temel Android, modem, pil ve depolama bilgilerini topla.", z=0.64)
        self._add_button("Tanılamayı başlat", self._run_diagnostics, -0.05, 0.5)
        self._add_button("Raporu dışa aktar", self._export_report, 0.81, 0.5)

    def _run_diagnostics(self) -> None:
        device = self._require_device(DeviceMode.ADB)
        if device is None:
            return

        def run_queries() -> str:
            results = []
            for label, arguments in _DIAGNOSTIC_QUERIES:
                result = self.runner.adb_shell(device.identifier, arguments)
                results.append(f"{label}: {result.stdout or result.stderr or 'Bulunamadı'}")
            return "\n\n".join(results)

        def done(value: object) -> None:
            text = str(value)
            self._set_output(text)
            self._record("Salt okunur cihaz tanılama", "Tamamlandı")
            self._set_status("Tanılama tamamlandı")

        self._submit("Cihaz tanılaması", run_queries, done)

    def _export_report(self) -> None:
        if self.output_text is None:
            return
        content = self.output_text.getText()
        if not content.strip():
            self._set_status("Önce tanılama raporu oluşturun")
            return
        from tkinter import Tk, filedialog

        root = Tk()
        root.withdraw()
        try:
            path = filedialog.asksaveasfilename(
                title="Tanılama raporunu kaydet",
                defaultextension=".txt",
                filetypes=(("Metin dosyası", "*.txt"),),
            )
        finally:
            root.destroy()
        if path:
            try:
                Path(path).write_text(content, encoding="utf-8")
            except OSError as error:
                self._set_output(f"Rapor kaydedilemedi: {error}")
                return
            self._record("Tanılama raporu dışa aktarma", "Tamamlandı")
            self._set_status("Rapor kaydedildi")

    def _page_imei(self) -> None:
        self._add_text("IMEI görüntüleme salt okunurdur. Değerler varsayılan olarak maskelenir.", z=0.64)
        self.imei_entry = self._add_entry("IMEI biçimini doğrula", z=0.45)
        self._add_button("Biçim ve Luhn doğrula", self._validate_imei_input, -0.05, 0.34)
        self._add_button("Cihazdaki IMEI'leri oku", self._read_imeis, 0.81, 0.34)
        self._add_button("Tam değerleri göster / gizle", self._toggle_imei_visibility, -0.05, 0.24)

    def _validate_imei_input(self) -> None:
        result = validate_imei(self.imei_entry.get())
        self._set_output(result.message)
        self._record("IMEI biçim doğrulama", "Geçerli" if result.valid else "Geçersiz")

    def _read_imeis(self) -> None:
        device = self._require_device(DeviceMode.ADB)
        if device is None:
            return

        def read_property(property_name: str) -> str:
            result = self.runner.adb_shell(device.identifier, ("getprop", property_name))
            return result.stdout

        def done(value: object) -> None:
            self.last_imeis = value
            self._render_imeis()
            self._record("IMEI salt okunur kontrolü", "Tamamlandı")

        self._submit("IMEI bilgisi okuma", lambda: read_accessible_imeis(read_property), done)

    def _toggle_imei_visibility(self) -> None:
        self.reveal_imeis = not self.reveal_imeis
        self._render_imeis()

    def _render_imeis(self) -> None:
        if not self.last_imeis:
            self._set_output("Bu cihazda standart ADB özelliklerinden erişilebilen IMEI bulunamadı.")
            return
        lines = []
        for slot, info in self.last_imeis.items():
            value = info.value if self.reveal_imeis else mask_imei(info.value)
            lines.append(f"{slot}: {value} • {info.status}")
        self._set_output("\n".join(lines))

    def _page_backups(self, category: str | None) -> None:
        self.backup_category = category or "Other"
        self._add_text(
            "Önceden oluşturulmuş yerel yedeklerin SHA-256 kataloğu. Cihaza okuma veya geri yükleme yapılmaz.",
            z=0.64,
        )
        self._add_button("Yedek dosyası seç ve kataloğa ekle", self._add_backup_file, -0.05, 0.51)
        self._add_button("Kataloğu yenile", lambda: self.navigate(self.current_page), 0.81, 0.51)
        try:
            records = load_backups()
        except (OSError, ValueError, TypeError) as error:
            self._add_text(f"Katalog açılamadı: {error}", z=0.36, color=(1, 0.53, 0.47, 1))
            return
        matching = [record for record in records if category is None or record.category.casefold() == category.casefold()]
        lines = [
            f"{record.category} • {Path(record.source_path).name} • {record.size_bytes:,} bayt\nSHA-256: {record.sha256}"
            for record in matching[-5:]
        ]
        self._set_output("\n\n".join(lines) if lines else "Bu kategoride kayıtlı yedek yok.")

    def _add_backup_file(self) -> None:
        path = self._choose_file("Yedek dosyasını seçin")
        if not path:
            return
        category = self.backup_category
        self._submit(
            "Yedek bütünlük kaydı",
            lambda: record_backup(path, category),
            lambda record: self._backup_recorded(record, category),
        )

    def _backup_recorded(self, record, category: str) -> None:
        self._set_output(f"{category} yedeği kaydedildi.\nDosya: {record.source_path}\nSHA-256: {record.sha256}")
        self._set_status("Yedek kataloğa eklendi")
        self._record(f"{category} yedek bütünlük kaydı", "Tamamlandı")

    def _page_history(self) -> None:
        self._add_text("Son güvenli işlemler. Seri numaraları ve IMEI değerleri geçmişe yazılmaz.", z=0.64)
        try:
            events = load_history()
        except (OSError, ValueError, TypeError) as error:
            self._set_output(f"İşlem geçmişi açılamadı: {error}")
            return
        lines = [f"{event.timestamp} • {event.operation} • {event.result}" for event in events[-12:]]
        self._set_output("\n".join(lines) if lines else "Henüz işlem kaydı yok.")
        self._add_button("Yenile", lambda: self.navigate("history"), -0.05, 0.5)

    def _page_apps(self) -> None:
        self._add_text("Yalnızca kullanıcı uygulamalarını listele; sistem paketlerine dokunulmaz.", z=0.64)
        self._add_button("Kullanıcı uygulamalarını listele", self._list_user_apps, -0.05, 0.51)
        self._add_button("APK yükle", self._install_apk, 0.81, 0.51)
        self.package_entry = self._add_entry("Listelenen bir paket adını kaldır", z=0.37, width=35)
        self._add_button("Seçili paketi kaldır", self._uninstall_package, -0.05, 0.27)
        if self.user_packages:
            self._set_output("Listelenen paketler:\n" + "\n".join(self.user_packages[:12]))

    def _list_user_apps(self) -> None:
        device = self._require_device(DeviceMode.ADB)
        if device is None:
            return

        def done(value: object) -> None:
            result = value
            self.user_packages = parse_user_packages(result.stdout)
            self._set_output("\n".join(self.user_packages) if self.user_packages else "Kullanıcı uygulaması bulunamadı.")
            self._set_status(f"{len(self.user_packages)} kullanıcı uygulaması")
            self._record("Kullanıcı uygulama envanteri", "Tamamlandı")

        self._submit(
            "Uygulama envanteri",
            lambda: self.runner.adb_shell(device.identifier, ("pm", "list", "packages", "-3")),
            done,
        )

    def _install_apk(self) -> None:
        device = self._require_device(DeviceMode.ADB)
        if device is None:
            return
        path = self._choose_file("Güvendiğiniz APK dosyasını seçin", (("Android APK", "*.apk"),))
        if not path or Path(path).suffix.casefold() != ".apk":
            return
        if not self._confirm("Seçilen APK bağlı ADB cihazına yüklensin mi?"):
            return
        self._submit(
            "APK yükleme",
            lambda: self.runner.run("adb", ("-s", device.identifier, "install", path)),
            lambda result: self._command_completed("APK yükleme", result),
        )

    def _uninstall_package(self) -> None:
        device = self._require_device(DeviceMode.ADB)
        if device is None:
            return
        package = self.package_entry.get().strip()
        if package not in self.user_packages:
            self._set_output("Yalnızca önce listelenmiş kullanıcı uygulamaları kaldırılabilir.")
            return
        if not self._confirm(f"{package} kullanıcı uygulaması kaldırılsın mı?"):
            return
        self._submit(
            "Uygulama kaldırma",
            lambda: self.runner.run("adb", ("-s", device.identifier, "uninstall", package)),
            lambda result: self._command_completed("Uygulama kaldırma", result),
        )

    def _command_completed(self, title: str, result) -> None:
        self._set_output(result.stdout or result.stderr or "Komut çıktısı boş.")
        outcome = "Tamamlandı" if result.succeeded else "Başarısız"
        self._set_status(f"{title}: {outcome}")
        self._record(title, outcome)

    def _page_drivers(self) -> None:
        self._add_text("Sürücüleri yalnızca resmi üretici kaynaklarından indirin.", z=0.64)
        self._add_button("Windows USB aygıtlarını denetle", self._check_usb_devices, -0.05, 0.51)
        self._add_button("Yerel .inf sürücüsü kur", self._install_driver, 0.81, 0.51)
        for index, source in enumerate(DRIVER_SOURCES):
            column = index % 2
            row = index // 2
            self._add_button(
                f"{source.name} • Resmi kaynak",
                lambda item=source: webbrowser.open(item.official_url),
                -0.05 + column * 0.86,
                0.40 - row * 0.085,
                width=0.78,
            )

    def _check_usb_devices(self) -> None:
        if os.name != "nt":
            self._set_output("Windows USB aygıt envanteri yalnızca Windows'ta pnputil ile alınabilir.")
            return
        self._submit(
            "USB sürücü denetimi",
            lambda: self.runner.run("pnputil", ("/enum-devices", "/connected", "/class", "USB"), timeout=60),
            lambda result: self._command_completed("Windows USB sürücü denetimi", result),
        )

    def _install_driver(self) -> None:
        path = self._choose_file("Windows .inf sürücü dosyasını seçin", (("INF sürücüsü", "*.inf"),))
        if not path:
            return
        try:
            inf_path = validate_inf_file(path)
        except (FileNotFoundError, ValueError) as error:
            self._set_output(str(error))
            return
        if not self._confirm("Windows, sürücü kurulumunda yönetici onayı isteyecek. Devam edilsin mi?"):
            return
        script = (
            "$p=$args[0]; Start-Process -FilePath pnputil.exe "
            "-ArgumentList @('/add-driver',$p,'/install') -Verb RunAs -Wait"
        )
        self._submit(
            "Sürücü kurulumu",
            lambda: self.runner.run(
                "powershell",
                ("-NoProfile", "-Command", script, str(inf_path)),
                timeout=300,
            ),
            lambda result: self._command_completed("Sürücü kurulumu", result),
        )

    def _page_platform(self, platform: str) -> None:
        source = next(item for item in DRIVER_SOURCES if item.key == platform)
        title = "Qualcomm" if platform == "qualcomm" else "MediaTek"
        self._add_text(
            f"{title} cihaz tanılama ve üretici kaynakları. Lisanslı/üretici onaylı servis prosedürlerini kullanın.",
            z=0.64,
        )
        self._add_button(
            f"{title} resmi destek sayfasını aç",
            lambda: webbrowser.open(source.official_url),
            -0.05,
            0.5,
        )
        self._add_text(
            "Bu bölüm IMEI/NV yazma, kilit aşma veya modem/partition değişikliği yapmaz.",
            z=0.37,
            color=(0.96, 0.75, 0.32, 1),
        )

    def _page_recovery(self) -> None:
        self._add_text("Hesap ve cihaz sorunları için üreticinin resmi kurtarma kanallarını açın.", z=0.64)
        for index, resource in enumerate(RECOVERY_RESOURCES):
            column = index % 2
            row = index // 2
            self._add_button(
                resource.name,
                lambda item=resource: webbrowser.open(item.url),
                -0.05 + column * 0.86,
                0.48 - row * 0.1,
                width=0.78,
            )
            self._add_text(resource.purpose, x=-0.42 + column * 0.86, z=0.43 - row * 0.1, scale=0.015)

    def _page_plugins(self) -> None:
        self._add_text("Üretici/işlemci yetenek matrisi ve güvenli destek notları.", z=0.64)
        lines = []
        for plugin in PLUGINS:
            capabilities = ", ".join(capability.value for capability in plugin.capabilities)
            lines.append(f"{plugin.name}\n{capabilities}\n{plugin.notes}")
        self._set_output("\n\n".join(lines))

    def _page_firmware(self) -> None:
        self._add_text("Dosyayı inceleyin ve üreticinin yayımladığı SHA-256 ile karşılaştırın; cihaza yazılım yüklenmez.", z=0.64)
        self.hash_entry = self._add_entry("Üreticinin SHA-256 değeri (isteğe bağlı)", z=0.48, width=46)
        self._add_button("Firmware dosyasını seç ve incele", self._inspect_firmware, -0.05, 0.34)

    def _inspect_firmware(self) -> None:
        path = self._choose_file(
            "Firmware dosyasını seçin",
            (("Firmware", "*.zip *.img *.bin *.pac *.app"),),
        )
        if not path:
            return
        expected = self.hash_entry.get().strip().lower()

        def operation():
            inspection = inspect_firmware(path)
            if expected and (
                len(expected) != 64
                or any(character not in "0123456789abcdef" for character in expected)
            ):
                raise ValueError("SHA-256 değeri 64 onaltılık karakter olmalıdır.")
            if expected and expected != inspection.sha256:
                raise ValueError("Dosyanın SHA-256 özeti üreticinin sağladığı değerle eşleşmiyor.")
            return inspection

        def done(value: object) -> None:
            inspection = value
            details = (
                f"{inspection.path}\nBiçim: {inspection.format}\n"
                f"Boyut: {inspection.size_bytes:,} bayt\nSHA-256: {inspection.sha256}"
            )
            if expected:
                details += "\nÜretici hash eşleşmesi: doğrulandı"
            if inspection.warnings:
                details += "\nUyarılar:\n" + "\n".join(inspection.warnings)
            self._set_output(details)
            self._record("Firmware dosya inceleme", "Tamamlandı")

        self._submit("Firmware inceleme", operation, done)

    def _page_settings(self) -> None:
        self._add_text(
            f"Sürüm: {__version__}\nADB: {self.runner.adb_path or 'bulunamadı'}\n"
            f"Fastboot: {self.runner.fastboot_path or 'bulunamadı'}\n"
            f"Yedek kataloğu: {default_catalog_path()}\n"
            f"İşlem geçmişi: {history_path()}\n\n"
            "Kimlik koruması: IMEI klonlama/yazma, kilit aşma ve bölüm yazma bu uygulamada yoktur.",
            z=0.62,
            scale=0.021,
            wordwrap=70,
        )

    def _choose_file(self, title: str, filetypes=()) -> str:
        from tkinter import Tk, filedialog

        root = Tk()
        root.withdraw()
        try:
            return filedialog.askopenfilename(title=title, filetypes=filetypes or (("Tüm dosyalar", "*.*"),))
        finally:
            root.destroy()

    @staticmethod
    def _confirm(message: str) -> bool:
        from tkinter import Tk, messagebox

        root = Tk()
        root.withdraw()
        try:
            return messagebox.askyesno("OLD GSM Tools", message, parent=root)
        finally:
            root.destroy()

    def close_app(self) -> None:
        self.executor.shutdown(wait=False, cancel_futures=True)
        self.userExit()


def run() -> None:
    ThreeDToolsApp().run()
