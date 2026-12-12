from __future__ import annotations

import os
import re
import threading
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from .backups import default_catalog_path, load_backups, record_backup
from .commands import CommandRunner, ToolNotFoundError
from .drivers import DRIVER_SOURCES, validate_inf_file
from .firmware import inspect_firmware
from .history import history_path, load_history, record_operation
from .imei import validate_imei
from .imei_service import (
    ImeiSlotInfo,
    compare_imei,
    identify_chipset,
    mask_imei,
    read_accessible_imeis,
)
from .models import Device, DeviceMode
from .plugins import PLUGINS
from .recovery import RECOVERY_RESOURCES


class OldGsmToolsApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("OLD GSM Tools")
        self.geometry("1120x720")
        self.minsize(900, 620)
        self.configure(bg="#111827")
        self.runner = CommandRunner()
        self.devices: list[Device] = []
        self.imei_readouts: dict[str, ImeiSlotInfo] = {}
        self.detected_chipset = "Bilinmiyor"
        self.imei_vendor_status: dict[str, tk.StringVar] = {}
        self.selected_serial = tk.StringVar()
        self.status = tk.StringVar(value="Hazır")

        self._build_ui()
        self.after(150, self.refresh_devices)

    def _build_ui(self):
        self.columnconfigure(1, weight=1)
        self.rowconfigure(0, weight=1)

        sidebar = tk.Frame(self, bg="#0b1220", width=220)
        sidebar.grid(row=0, column=0, sticky="ns")
        sidebar.grid_propagate(False)

        tk.Label(
            sidebar,
            text="OLD GSM\nTOOLS",
            bg="#0b1220",
            fg="#f8fafc",
            font=("Segoe UI", 18, "bold"),
            justify="left",
            pady=22,
            padx=22,
        ).pack(anchor="w")

        nav = [
            ("Ana Sayfa", self.show_home),
            ("Cihaz Bilgileri", self.show_devices),
            ("IMEI TOOL", self.show_imei),
            ("NVRAM Yedekleme", lambda: self.show_backup_catalog("NV")),
            ("QCN Yönetimi", lambda: self.show_backup_catalog("QCN")),
            ("Yedeklerim", self.show_backup_catalog),
            ("Qualcomm Servis", lambda: self.show_platform_service("qualcomm")),
            ("MediaTek Servis", lambda: self.show_platform_service("mediatek")),
            ("Cihaz Tanılama", self.show_diagnostics),
            ("İşlem Geçmişi", self.show_history),
            ("Ayarlar", self.show_settings),
        ]
        for label, command in nav:
            tk.Button(
                sidebar,
                text=label,
                command=command,
                bg="#0b1220",
                fg="#cbd5e1",
                activebackground="#1e293b",
                activeforeground="#ffffff",
                relief="flat",
                anchor="w",
                padx=22,
                pady=8,
                font=("Segoe UI", 9),
            ).pack(fill="x")

        tk.Label(
            sidebar,
            text="DİĞER ARAÇLAR",
            bg="#0b1220",
            fg="#64748b",
            font=("Segoe UI", 8, "bold"),
            padx=22,
            pady=12,
        ).pack(anchor="w")
        utilities = [
            ("ADB / Fastboot", self.show_console),
            ("Uygulamalar", self.show_apps),
            ("Resmi Kurtarma", self.show_service_workflows),
            ("USB Sürücüleri", self.show_drivers),
            ("Üretici Modülleri", self.show_plugins),
            ("Firmware", self.show_firmware),
        ]
        for label, command in utilities:
            tk.Button(
                sidebar,
                text=label,
                command=command,
                bg="#0b1220",
                fg="#cbd5e1",
                activebackground="#1e293b",
                activeforeground="#ffffff",
                relief="flat",
                anchor="w",
                padx=22,
                pady=7,
                font=("Segoe UI", 9),
            ).pack(fill="x")

        self.content = tk.Frame(self, bg="#111827")
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

        self._pages: dict[str, tk.Frame] = {}
        self.show_home()

        status_bar = tk.Label(
            self,
            textvariable=self.status,
            bg="#020617",
            fg="#94a3b8",
            anchor="w",
            padx=12,
        )
        status_bar.grid(row=1, column=0, columnspan=2, sticky="ew")

    def _page(self, name: str, title: str) -> tk.Frame:
        existing = self._pages.get(name)
        if existing:
            existing.tkraise()
            return existing

        frame = tk.Frame(self.content, bg="#111827", padx=28, pady=24)
        frame.grid(row=0, column=0, sticky="nsew")
        frame.tkraise()
        self._pages[name] = frame
        tk.Label(
            frame,
            text=title,
            bg="#111827",
            fg="#f8fafc",
            font=("Segoe UI", 22, "bold"),
        ).pack(anchor="w", pady=(0, 18))
        return frame

    def _record_operation(self, operation: str, result: str):
        try:
            record_operation(operation, result)
        except (OSError, ValueError) as error:
            self.after(
                0,
                lambda message=str(error): messagebox.showerror(
                    "İşlem geçmişi kaydedilemedi",
                    message,
                ),
            )

    def show_home(self):
        frame = self._page("home", "OLD GSM Tools • Servis Merkezi")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True
        tk.Label(
            frame,
            text="Cihaz bağlantısı, salt okunur tanılama ve yerel yedek bütünlüğü araçları.",
            bg="#111827",
            fg="#94a3b8",
            wraplength=760,
            justify="left",
        ).pack(anchor="w")
        frame.device_summary = tk.StringVar(value="Bağlı cihaz: taranmadı")
        tk.Label(
            frame,
            textvariable=frame.device_summary,
            bg="#111827",
            fg="#e2e8f0",
            font=("Segoe UI", 13, "bold"),
            pady=18,
        ).pack(anchor="w")
        tk.Button(
            frame,
            text="Cihazları Tara",
            command=self.refresh_devices,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w")
        tk.Label(
            frame,
            text=(
                "Qualcomm / MediaTek servis sayfaları bilgilendirme ve resmi destek "
                "kaynakları sunar. IMEI/NV yazma, kilit aşma ve cihaz bölümü değiştirme "
                "işlemleri bu uygulamada bulunmaz."
            ),
            bg="#111827",
            fg="#fbbf24",
            wraplength=760,
            justify="left",
            pady=20,
        ).pack(anchor="w")

    def show_devices(self):
        frame = self._page("devices", "Cihaz Bilgileri")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        toolbar = tk.Frame(frame, bg="#111827")
        toolbar.pack(fill="x", pady=(0, 12))
        tk.Button(
            toolbar,
            text="Yenile",
            command=self.refresh_devices,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=16,
            pady=7,
        ).pack(side="left")
        tk.Button(
            toolbar,
            text="Windows USB sürücülerini denetle",
            command=self.check_driver_status,
            bg="#1e293b",
            fg="#e2e8f0",
            relief="flat",
            padx=16,
            pady=7,
        ).pack(side="left", padx=8)

        columns = ("serial", "mode", "state", "product", "model")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        tree.heading("serial", text="Seri No")
        tree.heading("mode", text="Bağlantı")
        tree.heading("state", text="Durum")
        tree.heading("product", text="Ürün")
        tree.heading("model", text="Model")
        tree.column("serial", width=440)
        tree.column("mode", width=110)
        tree.column("state", width=100)
        tree.column("product", width=150)
        tree.column("model", width=180)
        tree.pack(fill="both", expand=True)
        tree.bind("<<TreeviewSelect>>", lambda _event: self._select_device(tree))
        frame.tree = tree
        if self.devices:
            self._populate_devices(self.devices)

    def _select_device(self, tree: ttk.Treeview):
        selection = tree.selection()
        if selection:
            self.selected_serial.set(tree.item(selection[0], "values")[0])
            self.status.set(f"Seçili cihaz: {self.selected_serial.get()}")

    def refresh_devices(self):
        self.status.set("Cihazlar taranıyor...")

        def task():
            try:
                devices = self.runner.list_devices()
            except (ToolNotFoundError, TimeoutError) as error:
                self.after(0, lambda: messagebox.showerror("Araç bulunamadı", str(error)))
                self.after(0, lambda: self.status.set("Araçlar hazır değil"))
                return

            self.devices = devices
            self.after(0, lambda: self._populate_devices(devices))

        threading.Thread(target=task, daemon=True).start()

    def _populate_devices(self, devices: list[Device]):
        frame = self._pages.get("devices")
        if frame and hasattr(frame, "tree"):
            frame.tree.delete(*frame.tree.get_children())
            for device in devices:
                frame.tree.insert(
                    "",
                    "end",
                    values=(
                        device.identifier,
                        device.mode.value,
                        device.state,
                        device.product,
                        device.model,
                    ),
                )
        self.status.set(f"{len(devices)} cihaz bulundu")
        home = self._pages.get("home")
        if home and hasattr(home, "device_summary"):
            home.device_summary.set(f"Bağlı cihaz: {len(devices)}")
        self._record_operation("Cihaz tarama", f"{len(devices)} cihaz")

    def show_diagnostics(self):
        frame = self._page("diagnostics", "Cihaz Tanılama")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True
        tk.Label(
            frame,
            text="Seçili cihazın güvenli, salt okunur sistem bilgilerini toplar.",
            bg="#111827",
            fg="#94a3b8",
        ).pack(anchor="w")
        tk.Button(
            frame,
            text="Tanılamayı Başlat",
            command=self.run_diagnostics,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w", pady=16)
        tk.Button(
            frame,
            text="Raporu dışa aktar",
            command=self.export_diagnostic_report,
            bg="#1e293b",
            fg="#e2e8f0",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w", pady=(0, 12))
        output = tk.Text(frame, bg="#020617", fg="#dbeafe", insertbackground="#ffffff")
        output.pack(fill="both", expand=True)
        frame.output = output

    def run_diagnostics(self):
        serial = self.selected_serial.get()
        if not serial:
            messagebox.showwarning("Cihaz seçin", "Önce Cihazlar sekmesinden bir cihaz seçin.")
            return
        output = self._pages["diagnostics"].output
        output.delete("1.0", "end")
        self.status.set("Tanılama çalışıyor...")

        commands = (
            ("Model", ("getprop", "ro.product.model")),
            ("Üretici", ("getprop", "ro.product.manufacturer")),
            ("Cihaz", ("getprop", "ro.product.device")),
            ("İşlemci platformu", ("getprop", "ro.board.platform")),
            ("Android sürümü", ("getprop", "ro.build.version.release")),
            ("Güvenlik yaması", ("getprop", "ro.build.version.security_patch")),
            ("Baseband sürümü", ("getprop", "gsm.version.baseband")),
            ("Pil durumu", ("dumpsys", "battery")),
            ("/data depolama", ("df", "-h", "/data")),
            ("Bootloader", ("getprop", "ro.bootloader")),
        )

        def task():
            lines = []
            for label, command in commands:
                try:
                    result = self.runner.adb_shell(serial, command)
                    value = result.stdout or result.stderr or "Bulunamadı"
                except (ToolNotFoundError, TimeoutError) as error:
                    value = str(error)
                lines.append(f"{label}: {value}")
            self.after(0, lambda: output.insert("end", "\n".join(lines)))
            self.after(0, lambda: self.status.set("Tanılama tamamlandı"))
            self._record_operation("Salt okunur cihaz tanılama", "Tamamlandı")

        threading.Thread(target=task, daemon=True).start()

    def export_diagnostic_report(self):
        frame = self._pages.get("diagnostics")
        if not frame or not hasattr(frame, "output"):
            messagebox.showwarning("Tanılama yok", "Önce cihaz tanılamasını çalıştırın.")
            return
        report = frame.output.get("1.0", "end").strip()
        if not report:
            messagebox.showwarning("Tanılama yok", "Dışa aktarılacak rapor bulunamadı.")
            return
        path = filedialog.asksaveasfilename(
            title="Tanılama raporunu kaydet",
            defaultextension=".txt",
            filetypes=(("Metin raporu", "*.txt"),),
        )
        if not path:
            return
        try:
            Path(path).write_text(report + "\n", encoding="utf-8")
        except OSError as error:
            messagebox.showerror("Rapor kaydedilemedi", str(error))
            return
        self._record_operation("Tanılama raporu dışa aktarma", "Tamamlandı")
        self.status.set("Tanılama raporu kaydedildi")

    def show_imei(self):
        frame = self._page("imei", "IMEI TOOL")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        tk.Label(
            frame,
            text=(
                "Salt okunur IMEI algılama, çift SIM doğrulama ve resmi servis yönlendirmesi. "
                "Desteklenmeyen cihazlarda açık durum mesajı gösterilir."
            ),
            bg="#111827",
            fg="#94a3b8",
            wraplength=800,
            justify="left",
        ).pack(anchor="w", pady=(0, 12))

        notebook = ttk.Notebook(frame)
        notebook.pack(fill="both", expand=True)
        frame.notebook = notebook

        read_tab = self._imei_tab(notebook, "IMEI Oku", "Oku")
        tk.Label(
            read_tab,
            text="Seçili cihazda yalnızca ADB ile erişilebilen Android özellikleri okunur; root veya ayrıcalıklı servis çağrısı yapılmaz.",
            bg="#111827",
            fg="#94a3b8",
            wraplength=740,
            justify="left",
        ).pack(anchor="w")
        read_toolbar = tk.Frame(read_tab, bg="#111827")
        read_toolbar.pack(fill="x", pady=12)
        tk.Button(
            read_toolbar,
            text="Erişilebilir IMEI bilgilerini oku",
            command=self.read_device_imeis,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=7,
        ).pack(side="left")
        self.imei_reveal = tk.BooleanVar(value=False)
        tk.Checkbutton(
            read_toolbar,
            text="Tam IMEI değerlerini göster",
            variable=self.imei_reveal,
            command=self._render_imei_readouts,
            bg="#111827",
            fg="#cbd5e1",
            selectcolor="#020617",
            activebackground="#111827",
        ).pack(side="left", padx=12)
        self.imei_read_status = tk.StringVar(value="Yetkili ADB cihazı seçip okumayı başlatın.")
        tk.Label(
            read_tab,
            textvariable=self.imei_read_status,
            bg="#111827",
            fg="#cbd5e1",
            justify="left",
        ).pack(anchor="w")
        self.imei_read_output = tk.Text(
            read_tab,
            bg="#020617",
            fg="#dbeafe",
            insertbackground="#ffffff",
            height=8,
        )
        self.imei_read_output.pack(fill="both", expand=True, pady=(12, 0))

        self.imei_slot_status: dict[str, tk.StringVar] = {}
        self.imei_slot_value: dict[str, tk.StringVar] = {}
        for slot, title, tab_text in (
            ("IMEI 1", "IMEI 1 Bilgileri", "IMEI 1"),
            ("IMEI 2", "IMEI 2 Bilgileri", "IMEI 2"),
        ):
            tab = self._imei_tab(notebook, title, tab_text)
            self.imei_slot_status[slot] = tk.StringVar(value="Henüz okunmadı")
            self.imei_slot_value[slot] = tk.StringVar(value="Erişilemiyor")
            tk.Label(tab, textvariable=self.imei_slot_status[slot], bg="#111827", fg="#cbd5e1").pack(
                anchor="w", pady=(12, 8)
            )
            tk.Label(
                tab,
                textvariable=self.imei_slot_value[slot],
                bg="#111827",
                fg="#f8fafc",
                font=("Segoe UI", 13, "bold"),
            ).pack(anchor="w")

        backup_tab = self._imei_tab(notebook, "Orijinal IMEI Yedeği", "Yedek")
        tk.Label(
            backup_tab,
            text=(
                "Uygulama cihazdan IMEI çekmez veya IMEI yedeği saklamaz. Orijinal kimlik "
                "yedekleme/geri yükleme için üreticinin yetkili servis prosedürünü kullanın. "
                "Bu uygulamada cihaza yazma veya geri yükleme işlemi yoktur."
            ),
            bg="#111827",
            fg="#cbd5e1",
            wraplength=740,
            justify="left",
        ).pack(anchor="w", pady=(12, 14))
        self._add_official_support_controls(backup_tab)

        validation_tab = self._imei_tab(notebook, "IMEI Doğrulama", "Doğrula")
        validation_entries = self._imei_entries(validation_tab)
        validation_result = tk.StringVar()
        tk.Button(
            validation_tab,
            text="IMEI 1 / 2 doğrula",
            command=lambda: self._validate_imeis(validation_entries, validation_result),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=7,
        ).pack(anchor="w", pady=12)
        tk.Label(
            validation_tab,
            textvariable=validation_result,
            bg="#111827",
            fg="#cbd5e1",
            justify="left",
        ).pack(anchor="w")

        integrity_tab = self._imei_tab(notebook, "IMEI Bütünlük Kontrolü", "Bütünlük")
        integrity_entries = self._imei_entries(integrity_tab)
        integrity_result = tk.StringVar(
            value="Önce cihazdan erişilebilen IMEI değerlerini okuyun; sonra orijinal değerlerle karşılaştırın."
        )
        tk.Button(
            integrity_tab,
            text="Erişilebilir cihaz değerleriyle karşılaştır",
            command=lambda: self._check_imei_integrity(integrity_entries, integrity_result),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=7,
        ).pack(anchor="w", pady=12)
        tk.Label(
            integrity_tab,
            textvariable=integrity_result,
            bg="#111827",
            fg="#cbd5e1",
            justify="left",
        ).pack(anchor="w")

        for platform, title in (
            ("qualcomm", "Qualcomm IMEI Servisi"),
            ("mediatek", "MediaTek IMEI Servisi"),
        ):
            tab = self._imei_tab(notebook, title, platform.capitalize())
            self._build_imei_vendor_tab(tab, platform)

        repair_tab = self._imei_tab(notebook, "Yetkili IMEI Onarımı", "Onarım")
        tk.Label(
            repair_tab,
            text=(
                "Onarım veya geri yükleme yalnızca orijinal cihaz için üreticinin yetkili "
                "servis prosedürüyle yapılabilir. Bu uygulama IMEI yazmaz, kopyalamaz veya "
                "değiştirmez."
            ),
            bg="#111827",
            fg="#cbd5e1",
            wraplength=740,
            justify="left",
        ).pack(anchor="w", pady=(12, 14))
        self._add_official_support_controls(repair_tab)

        log_tab = self._imei_tab(notebook, "IMEI İşlem Kayıtları", "Kayıtlar")
        tk.Label(
            log_tab,
            text="Kayıtlar yalnızca işlem türü ve sonucu içerir; IMEI veya cihaz seri numarası saklanmaz.",
            bg="#111827",
            fg="#94a3b8",
            wraplength=740,
            justify="left",
        ).pack(anchor="w")
        tk.Button(
            log_tab,
            text="Kayıtları yenile",
            command=self.refresh_imei_history,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=7,
        ).pack(anchor="w", pady=10)
        self.imei_log_tree = ttk.Treeview(
            log_tab,
            columns=("timestamp", "operation", "result"),
            show="headings",
            height=9,
        )
        for column, heading, width in (
            ("timestamp", "Zaman", 240),
            ("operation", "İşlem", 270),
            ("result", "Sonuç", 180),
        ):
            self.imei_log_tree.heading(column, text=heading)
            self.imei_log_tree.column(column, width=width)
        self.imei_log_tree.pack(fill="both", expand=True)
        self.refresh_imei_history()

    @staticmethod
    def _imei_tab(
        notebook: ttk.Notebook,
        title: str,
        tab_text: str | None = None,
    ) -> tk.Frame:
        tab = tk.Frame(notebook, bg="#111827", padx=16, pady=14)
        notebook.add(tab, text=tab_text or title)
        tk.Label(
            tab,
            text=title,
            bg="#111827",
            fg="#f8fafc",
            font=("Segoe UI", 14, "bold"),
        ).pack(anchor="w", pady=(0, 10))
        return tab

    @staticmethod
    def _imei_entries(parent: tk.Frame) -> list[tk.Entry]:
        entries = []
        for label in ("IMEI 1", "IMEI 2 (isteğe bağlı)"):
            tk.Label(parent, text=label, bg="#111827", fg="#cbd5e1").pack(
                anchor="w", pady=(12, 4)
            )
            entry = tk.Entry(parent, bg="#020617", fg="#f8fafc", insertbackground="#ffffff")
            entry.pack(fill="x", ipady=7)
            entries.append(entry)
        return entries

    def read_device_imeis(self):
        serial = self.selected_serial.get()
        if not serial:
            messagebox.showwarning("Cihaz seçin", "Önce yetkili bir ADB cihazı seçin.")
            return
        selected_device = next(
            (device for device in self.devices if device.identifier == serial),
            None,
        )
        if (
            selected_device is None
            or selected_device.mode is not DeviceMode.ADB
            or selected_device.state != "device"
        ):
            messagebox.showerror(
                "ADB erişimi gerekli",
                "IMEI bilgisi yalnızca ADB yetkilendirmesi verilmiş desteklenen cihazlarda okunabilir.",
            )
            return
        self.imei_read_status.set("Android özellikleri okunuyor...")
        self.imei_read_output.delete("1.0", "end")

        def task():
            try:
                values = read_accessible_imeis(
                    lambda property_name: self.runner.adb_shell(
                        serial,
                        ("getprop", property_name),
                    ).stdout
                )
                platform_value = self.runner.adb_shell(
                    serial,
                    ("getprop", "ro.board.platform"),
                ).stdout
                self.detected_chipset = identify_chipset(platform_value)
                self.imei_readouts = values
                if values:
                    summary = (
                        f"{len(values)} SIM yuvası okundu • işlemci: {self.detected_chipset}"
                    )
                else:
                    summary = (
                        "Bu cihaz/Android sürümü IMEI özelliklerini sunmuyor. "
                        f"İşlemci: {self.detected_chipset}. Yetkili üretici servisine başvurun."
                    )
                self.after(0, lambda: self.imei_read_status.set(summary))
                self.after(0, lambda: self._render_imei_readouts())
                self.after(0, self._refresh_imei_vendor_status)
                self._record_operation(
                    "IMEI okuma",
                    f"{len(values)} erişilebilir yuva" if values else "Cihaz tarafından sunulmuyor",
                )
            except (ToolNotFoundError, TimeoutError) as error:
                message = str(error)
                self.after(0, lambda: self.imei_read_status.set(message))
                self.after(0, lambda: self.imei_read_output.insert("end", message))
                self._record_operation("IMEI okuma", "Desteklenmiyor veya erişilemiyor")

        threading.Thread(target=task, daemon=True).start()

    def _render_imei_readouts(self):
        reveal = self.imei_reveal.get()
        for slot in ("IMEI 1", "IMEI 2"):
            info = self.imei_readouts.get(slot)
            if not info:
                self.imei_slot_status[slot].set("Bu cihaz tarafından sunulmuyor")
                self.imei_slot_value[slot].set("Erişilemiyor")
                continue
            self.imei_slot_status[slot].set(
                f"{info.status} • kaynak: {info.property_name} • işlemci: {self.detected_chipset}"
            )
            self.imei_slot_value[slot].set(info.value if reveal else mask_imei(info.value))
        if hasattr(self, "imei_read_output"):
            lines = []
            for slot, info in self.imei_readouts.items():
                value = info.value if reveal else mask_imei(info.value)
                lines.append(f"{slot}: {value} • {info.status} • {info.property_name}")
            self.imei_read_output.delete("1.0", "end")
            if not lines:
                lines = ["Desteklenen IMEI özelliği bulunamadı."]
            self.imei_read_output.insert("end", "\n".join(lines))

    def _validate_imeis(self, entries: list[tk.Entry], result: tk.StringVar):
        lines = []
        all_valid = True
        for index, entry in enumerate(entries, start=1):
            value = entry.get().strip()
            if not value:
                continue
            validation = validate_imei(value)
            all_valid = all_valid and validation.valid
            masked = mask_imei(validation.normalized)
            lines.append(f"IMEI {index} ({masked}): {validation.message}")
        result.set("\n".join(lines) if lines else "Doğrulanacak IMEI girilmedi.")
        if lines:
            self._record_operation(
                "IMEI biçim doğrulama",
                "Geçerli" if all_valid else "Geçersiz",
            )

    def _check_imei_integrity(
        self,
        entries: list[tk.Entry],
        result: tk.StringVar,
    ):
        lines = []
        for index, entry in enumerate(entries, start=1):
            expected = entry.get().strip()
            if not expected:
                continue
            slot = f"IMEI {index}"
            actual = self.imei_readouts.get(slot)
            if not actual:
                lines.append(f"{slot}: Desteklenmiyor; cihaz değeri okunamadı.")
            elif compare_imei(expected, actual.value):
                lines.append(f"{slot}: Girdiğiniz orijinal değerle eşleşiyor.")
            else:
                lines.append(f"{slot}: Eşleşmiyor veya değerlerden biri geçersiz.")
        result.set(
            "\n".join(lines)
            if lines
            else "Karşılaştırmak için size ait orijinal IMEI değerini girin."
        )
        if lines:
            self._record_operation("IMEI bütünlük karşılaştırması", "Tamamlandı")

    def _build_imei_vendor_tab(self, tab: tk.Frame, platform: str):
        source = next(item for item in DRIVER_SOURCES if item.key == platform)
        status = tk.StringVar(value=f"Algılanan işlemci: {self.detected_chipset}")
        self.imei_vendor_status[platform] = status
        tk.Label(
            tab,
            text=(
                f"Platform modülü: {source.name}\n\n"
                "Bu bölüm yalnızca erişilebilir cihaz bilgileri ve resmi destek bağlantılarını "
                "kullanır. Özel servis moduna girmez, NV/QCN yazmaz veya cihaz kimliğini değiştirmez."
            ),
            bg="#111827",
            fg="#cbd5e1",
            justify="left",
            wraplength=740,
        ).pack(anchor="w", pady=(12, 14))
        tk.Label(
            tab,
            textvariable=status,
            bg="#111827",
            fg="#f8fafc",
            font=("Segoe UI", 11, "bold"),
        ).pack(anchor="w", pady=(0, 12))
        tk.Button(
            tab,
            text="Resmi platform desteğini aç",
            command=lambda: webbrowser.open(source.official_url),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=7,
        ).pack(anchor="w")

    def _refresh_imei_vendor_status(self):
        for status in self.imei_vendor_status.values():
            status.set(f"Algılanan işlemci: {self.detected_chipset}")

    def _add_official_support_controls(self, parent: tk.Frame):
        names = [resource.name for resource in RECOVERY_RESOURCES]
        selected = tk.StringVar(value=names[0])
        ttk.Combobox(
            parent,
            textvariable=selected,
            values=names,
            state="readonly",
            width=42,
        ).pack(anchor="w", pady=(0, 8))
        tk.Button(
            parent,
            text="Resmi üretici desteğini aç",
            command=lambda: self._open_imei_support(selected.get()),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=14,
            pady=7,
        ).pack(anchor="w")

    @staticmethod
    def _open_imei_support(selected_name: str):
        resource = next(
            (item for item in RECOVERY_RESOURCES if item.name == selected_name),
            None,
        )
        if resource:
            webbrowser.open(resource.url)

    def refresh_imei_history(self):
        tree = getattr(self, "imei_log_tree", None)
        if not tree:
            return
        try:
            events = load_history()
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("IMEI kayıtları açılamadı", str(error))
            return
        tree.delete(*tree.get_children())
        for event in events:
            if event.operation.startswith("IMEI"):
                tree.insert("", "end", values=(event.timestamp, event.operation, event.result))

    def show_console(self):
        frame = self._page("console", "ADB / Fastboot")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        self._add_action(frame, "ADB bağlantı durumunu göster", ("adb", ("get-state",)))
        for variable in ("product", "current-slot", "unlocked", "is-userspace", "version-bootloader"):
            self._add_action(
                frame,
                f"Fastboot: {variable}",
                ("fastboot", ("getvar", variable)),
            )
        self._add_action(frame, "ADB ile yeniden başlat", ("adb", ("reboot",)))
        self._add_action(frame, "Bootloader'a yeniden başlat", ("adb", ("reboot", "bootloader")))

        output = tk.Text(frame, bg="#020617", fg="#dbeafe", insertbackground="#ffffff")
        output.pack(fill="both", expand=True, pady=(12, 0))
        frame.output = output

    def show_apps(self):
        frame = self._page("apps", "Uygulama Yönetimi")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        tk.Label(
            frame,
            text="Yalnızca üçüncü taraf kullanıcı paketleri listelenir. Sistem uygulamalarına dokunulmaz.",
            bg="#111827",
            fg="#94a3b8",
            wraplength=760,
            justify="left",
        ).pack(anchor="w")
        toolbar = tk.Frame(frame, bg="#111827")
        toolbar.pack(fill="x", pady=16)
        for label, command in (
            ("Yenile", self.list_user_apps),
            ("APK yükle", self.install_user_apk),
            ("Seçili kullanıcı uygulamasını kaldır", self.uninstall_selected_user_app),
        ):
            tk.Button(
                toolbar,
                text=label,
                command=command,
                bg="#2563eb" if label == "Yenile" else "#1e293b",
                fg="#ffffff",
                relief="flat",
                padx=14,
                pady=7,
            ).pack(side="left", padx=(0, 8))
        tree = ttk.Treeview(frame, columns=("package",), show="headings", height=14)
        tree.heading("package", text="Kullanıcı paketi")
        tree.column("package", width=680)
        tree.pack(fill="both", expand=True)
        frame.tree = tree
        frame.status = tk.StringVar(value="Cihaz seçip kullanıcı paketlerini listeleyin.")
        tk.Label(frame, textvariable=frame.status, bg="#111827", fg="#94a3b8").pack(
            anchor="w", pady=(8, 0)
        )

    def list_user_apps(self):
        serial = self.selected_serial.get()
        if not serial:
            messagebox.showwarning("Cihaz seçin", "Önce Cihazlar sekmesinden bir cihaz seçin.")
            return
        frame = self._pages["apps"]
        frame.tree.delete(*frame.tree.get_children())
        frame.status.set("Uygulama envanteri oluşturuluyor...")
        self.status.set("Uygulama envanteri oluşturuluyor...")

        def task():
            try:
                result = self.runner.adb_shell(serial, ("pm", "list", "packages", "-3"))
                if not result.succeeded:
                    raise RuntimeError(result.stderr or "Paket envanteri alınamadı.")
                packages = self._parse_user_packages(result.stdout)
                self.after(0, lambda: self._populate_user_apps(packages))
                self._record_operation(
                    "Kullanıcı uygulaması envanteri",
                    f"{len(packages)} paket",
                )
            except (ToolNotFoundError, TimeoutError, RuntimeError) as error:
                message = str(error)
                self.after(0, lambda: frame.status.set(message))
                self._record_operation("Kullanıcı uygulaması envanteri", "Başarısız")

        threading.Thread(target=task, daemon=True).start()

    @staticmethod
    def _is_valid_package(package: str) -> bool:
        return bool(re.fullmatch(r"[A-Za-z0-9_]+(?:\.[A-Za-z0-9_]+)+", package))

    @classmethod
    def _parse_user_packages(cls, output: str) -> list[str]:
        packages = {
            package
            for line in output.splitlines()
            if line.startswith("package:")
            for package in (line.partition(":")[2].strip(),)
            if cls._is_valid_package(package)
        }
        return sorted(packages)

    def _populate_user_apps(self, packages: list[str]):
        frame = self._pages["apps"]
        frame.tree.delete(*frame.tree.get_children())
        for package in packages:
            frame.tree.insert("", "end", values=(package,))
        frame.status.set(f"{len(packages)} kullanıcı paketi bulundu")
        self.status.set("Uygulama envanteri tamamlandı")

    def install_user_apk(self):
        serial = self.selected_serial.get()
        if not serial:
            messagebox.showwarning("Cihaz seçin", "Önce ADB cihazı seçin.")
            return
        path = filedialog.askopenfilename(
            title="Yüklemek istediğiniz APK'yı seçin",
            filetypes=(("Android paketi", "*.apk"),),
        )
        if not path:
            return
        if not messagebox.askyesno(
            "APK yüklemesini onayla",
            "Seçilen APK, ADB ile bağlı cihaza yüklenecek. Yalnızca güvendiğiniz paketi yükleyin. Devam edilsin?",
        ):
            return
        frame = self._pages["apps"]
        frame.status.set("APK yükleniyor...")

        def task():
            try:
                result = self.runner.run("adb", ("-s", serial, "install", path), timeout=180)
                message = result.stdout or result.stderr or "ADB kurulum sonucu boş döndü."
                outcome = "Başarılı" if result.succeeded else "Başarısız"
            except (ToolNotFoundError, TimeoutError) as error:
                message = str(error)
                outcome = "Başarısız"
            self.after(0, lambda: frame.status.set(message))
            self._record_operation("Kullanıcı APK yükleme", outcome)
            if outcome == "Başarılı":
                self.after(0, self.list_user_apps)

        threading.Thread(target=task, daemon=True).start()

    def uninstall_selected_user_app(self):
        serial = self.selected_serial.get()
        frame = self._pages["apps"]
        selection = frame.tree.selection()
        if not serial:
            messagebox.showwarning("Cihaz seçin", "Önce ADB cihazı seçin.")
            return
        if not selection:
            messagebox.showwarning("Uygulama seçin", "Listeden kaldırılacak kullanıcı uygulamasını seçin.")
            return
        package = frame.tree.item(selection[0], "values")[0]
        if not self._is_valid_package(package):
            messagebox.showerror("Paket adı geçersiz", "Seçilen paket adı doğrulanamadı.")
            return
        if not messagebox.askyesno(
            "Kaldırmayı onayla",
            f"{package} uygulaması ve yerel uygulama verileri bu kullanıcıdan kaldırılacak. Devam edilsin?",
        ):
            return
        frame.status.set(f"{package} kaldırılıyor...")

        def task():
            try:
                result = self.runner.run("adb", ("-s", serial, "uninstall", package), timeout=120)
                message = result.stdout or result.stderr or "ADB kaldırma sonucu boş döndü."
                outcome = "Başarılı" if result.succeeded else "Başarısız"
            except (ToolNotFoundError, TimeoutError) as error:
                message = str(error)
                outcome = "Başarısız"
            self.after(0, lambda: frame.status.set(message))
            self._record_operation("Kullanıcı uygulaması kaldırma", outcome)
            if outcome == "Başarılı":
                self.after(0, self.list_user_apps)

        threading.Thread(target=task, daemon=True).start()

    def show_service_workflows(self):
        frame = self._page("service", "Resmi Hesap ve Cihaz Kurtarma")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        tk.Label(
            frame,
            text=(
                "Hesap veya ekran kilitlerini atlatma aracı içermez. Cihazın sahibi olarak "
                "Google ya da üretici hesabınızı kurtarmak ve resmi servis desteğine ulaşmak "
                "için aşağıdan güvenilir destek sayfasını açın."
            ),
            bg="#111827",
            fg="#94a3b8",
            wraplength=760,
            justify="left",
        ).pack(anchor="w")

        columns = ("name", "purpose", "url")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        tree.heading("name", text="Resmi kaynak")
        tree.heading("purpose", text="Kullanım")
        tree.heading("url", text="Adres")
        tree.column("name", width=210)
        tree.column("purpose", width=380)
        tree.column("url", width=340)
        tree.pack(fill="both", expand=True, pady=(18, 10))
        frame.tree = tree
        for index, resource in enumerate(RECOVERY_RESOURCES):
            tree.insert("", "end", iid=str(index), values=(resource.name, resource.purpose, resource.url))

        tk.Button(
            frame,
            text="Seçili Resmi Destek Sayfasını Aç",
            command=lambda: self.open_recovery_resource(frame),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w")

    def show_platform_service(self, platform: str):
        names = {"qualcomm": "Qualcomm Servis", "mediatek": "MediaTek Servis"}
        source_key = {"qualcomm": "qualcomm", "mediatek": "mediatek"}[platform]
        frame = self._page(f"platform_{platform}", names[platform])
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True
        source = next(item for item in DRIVER_SOURCES if item.key == source_key)
        tk.Label(
            frame,
            text=(
                f"{source.name}\n\n"
                "Bu modül bağlantı ve genel tanılama içindir. EDL/BROM erişimi, NV/QCN "
                "okuma-yazma, bölüm değiştirme, kilit aşma ve firmware yazma işlevleri "
                "sunulmaz. Üreticinin resmi destek kaynaklarını kullanın."
            ),
            bg="#111827",
            fg="#cbd5e1",
            justify="left",
            wraplength=760,
        ).pack(anchor="w")
        tk.Button(
            frame,
            text="Resmi destek sayfasını aç",
            command=lambda: webbrowser.open(source.official_url),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w", pady=16)

    @staticmethod
    def open_recovery_resource(frame: tk.Frame):
        selection = frame.tree.selection()
        if not selection:
            messagebox.showwarning("Kaynak seçin", "Önce bir resmi destek kaynağı seçin.")
            return
        resource = RECOVERY_RESOURCES[int(selection[0])]
        webbrowser.open(resource.url)

    def show_backup_catalog(self, category_filter: str | None = None):
        page_key = f"backups_{category_filter or 'all'}"
        title = {
            "NV": "NVRAM / NV Yedekleme",
            "QCN": "QCN Yönetimi",
            None: "Yedeklerim • Bütünlük Kataloğu",
        }.get(category_filter, "Yedeklerim • Bütünlük Kataloğu")
        frame = self._page(page_key, title)
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        tk.Label(
            frame,
            text=(
                "Yalnızca üreticinin/resmi servis aracının önceden oluşturduğu QCN, NV veya "
                "bölüm yedeklerini kayda alır. Dosya değiştirilmez, cihazdan okunmaz ve geri "
                "yüklenmez. Katalog yerel diskte kaynak yolu ve SHA-256 bilgisini saklar."
            ),
            bg="#111827",
            fg="#94a3b8",
            wraplength=800,
            justify="left",
        ).pack(anchor="w")

        toolbar = tk.Frame(frame, bg="#111827")
        toolbar.pack(fill="x", pady=(16, 10))
        tk.Button(
            toolbar,
            text="Resmi Araç Yedeğini Kaydet",
            command=lambda: self.add_backup_record(category_filter),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=16,
            pady=7,
        ).pack(side="left")
        tk.Button(
            toolbar,
            text="Kataloğu Yenile",
            command=lambda: self.refresh_backup_catalog(frame, category_filter),
            bg="#1e293b",
            fg="#e2e8f0",
            relief="flat",
            padx=16,
            pady=7,
        ).pack(side="left", padx=8)

        columns = ("category", "file", "size", "sha256", "recorded")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        for column, heading, width in (
            ("category", "Tür", 130),
            ("file", "Kaynak dosya", 270),
            ("size", "Boyut", 100),
            ("sha256", "SHA-256", 260),
            ("recorded", "Kaydedilme", 170),
        ):
            tree.heading(column, text=heading)
            tree.column(column, width=width)
        tree.pack(fill="both", expand=True)
        frame.tree = tree
        self.refresh_backup_catalog(frame, category_filter)

    def add_backup_record(self, category_filter: str | None = None):
        path = filedialog.askopenfilename(title="Resmi araçla oluşturulmuş yedek dosyasını seçin")
        if not path:
            return
        category = category_filter or simpledialog.askstring(
            "Yedek türü",
            "Türü girin (QCN, NV, Partition veya Other):",
            parent=self,
        )
        if not category:
            return
        try:
            record_backup(path, category)
        except (FileNotFoundError, OSError, ValueError) as error:
            messagebox.showerror("Yedek kataloğu hatası", str(error))
            return
        for key, frame in self._pages.items():
            if key.startswith("backups_") and hasattr(frame, "tree"):
                filter_for_page = key.removeprefix("backups_")
                self.refresh_backup_catalog(
                    frame,
                    None if filter_for_page == "all" else filter_for_page,
                )
        self._record_operation(f"{category} yedek bütünlük kaydı", "Tamamlandı")
        self.status.set("Yedek dosyası SHA-256 ile yerel kataloğa kaydedildi")

    def refresh_backup_catalog(
        self,
        frame: tk.Frame | None = None,
        category_filter: str | None = None,
    ):
        if frame is None:
            frame = self._pages.get(f"backups_{category_filter or 'all'}")
        if not frame or not hasattr(frame, "tree"):
            return
        try:
            records = load_backups()
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("Yedek kataloğu hatası", str(error))
            return
        frame.tree.delete(*frame.tree.get_children())
        for record in records:
            if category_filter and record.category.casefold() != category_filter.casefold():
                continue
            frame.tree.insert(
                "",
                "end",
                values=(
                    record.category,
                    record.source_path,
                    f"{record.size_bytes:,} bayt",
                    record.sha256,
                    record.recorded_at,
                ),
            )

    def show_history(self):
        frame = self._page("history", "İşlem Geçmişi")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True
        tk.Label(
            frame,
            text="İşlem adı ve sonuçları kaydedilir; cihaz seri numarası ve IMEI geçmişe yazılmaz.",
            bg="#111827",
            fg="#94a3b8",
        ).pack(anchor="w")
        tk.Button(
            frame,
            text="Yenile",
            command=self.refresh_history,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=16,
            pady=7,
        ).pack(anchor="w", pady=12)
        tree = ttk.Treeview(
            frame,
            columns=("timestamp", "operation", "result"),
            show="headings",
            height=14,
        )
        for column, heading, width in (
            ("timestamp", "Zaman", 260),
            ("operation", "İşlem", 330),
            ("result", "Sonuç", 200),
        ):
            tree.heading(column, text=heading)
            tree.column(column, width=width)
        tree.pack(fill="both", expand=True)
        frame.tree = tree
        self.refresh_history()

    def refresh_history(self):
        frame = self._pages.get("history")
        if not frame or not hasattr(frame, "tree"):
            return
        try:
            events = load_history()
        except (OSError, ValueError, TypeError) as error:
            messagebox.showerror("İşlem geçmişi hatası", str(error))
            return
        frame.tree.delete(*frame.tree.get_children())
        for event in events:
            frame.tree.insert("", "end", values=(event.timestamp, event.operation, event.result))

    def show_settings(self):
        frame = self._page("settings", "Ayarlar")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True
        settings = (
            ("ADB / Fastboot", "Android SDK Platform Tools kurulu veya PATH içinde olmalı."),
            ("Yedek kataloğu", str(default_catalog_path())),
            ("İşlem geçmişi", str(history_path())),
            ("Güvenlik", "IMEI/NV yazma, klonlama, kilit aşma ve bölüm yazma kapalıdır."),
        )
        for label, value in settings:
            tk.Label(
                frame,
                text=f"{label}: {value}",
                bg="#111827",
                fg="#cbd5e1",
                wraplength=780,
                justify="left",
                pady=9,
            ).pack(anchor="w")

    def show_drivers(self):
        frame = self._page("drivers", "USB Sürücüleri")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        tk.Label(
            frame,
            text=(
                "Cihazın işlemcisini ve markasını seçin. Sürücüler yalnızca resmi üretici "
                "kaynaklarından indirilmeli; kurulum için Windows yönetici onayı gerekir."
            ),
            bg="#111827",
            fg="#94a3b8",
            wraplength=760,
            justify="left",
        ).pack(anchor="w")

        toolbar = tk.Frame(frame, bg="#111827")
        toolbar.pack(fill="x", pady=(18, 12))
        tk.Button(
            toolbar,
            text="Seçili Kaynağı Aç",
            command=self.open_selected_driver_source,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=16,
            pady=7,
        ).pack(side="left", padx=(0, 8))
        tk.Button(
            toolbar,
            text="Yerel .inf Kur",
            command=self.install_local_driver,
            bg="#1e293b",
            fg="#e2e8f0",
            relief="flat",
            padx=16,
            pady=7,
        ).pack(side="left")

        columns = ("name", "categories", "notes")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        tree.heading("name", text="Sürücü")
        tree.heading("categories", text="Cihaz / işlemci")
        tree.heading("notes", text="Not")
        tree.column("name", width=250)
        tree.column("categories", width=240)
        tree.column("notes", width=430)
        tree.pack(fill="both", expand=True)
        frame.tree = tree

        for source in DRIVER_SOURCES:
            tree.insert(
                "",
                "end",
                values=(source.name, ", ".join(source.categories), source.notes),
                tags=(source.key,),
            )

        frame.output = tk.Text(frame, bg="#020617", fg="#dbeafe", insertbackground="#ffffff")
        frame.output.pack(fill="x", pady=(12, 0), ipady=6)

    def check_driver_status(self):
        frame = self._pages["drivers"]
        frame.output.delete("1.0", "end")
        if os.name != "nt":
            frame.output.insert(
                "end",
                "Windows sürücü envanteri yalnızca Windows üzerinde pnputil ile alınabilir.",
            )
            return
        frame.output.insert("end", "Bağlı USB aygıtlarının sürücü durumu okunuyor...")

        def task():
            try:
                result = self.runner.run(
                    "pnputil",
                    ("/enum-devices", "/connected", "/class", "USB"),
                    timeout=60,
                )
                output = result.stdout or result.stderr or "USB aygıtı döndürülmedi."
                outcome = "Tamamlandı" if result.succeeded else "Başarısız"
            except (ToolNotFoundError, TimeoutError) as error:
                output = str(error)
                outcome = "Başarısız"
            self.after(0, lambda: frame.output.delete("1.0", "end"))
            self.after(0, lambda: frame.output.insert("end", output))
            self._record_operation("Windows USB sürücü denetimi", outcome)

        threading.Thread(target=task, daemon=True).start()

    def open_selected_driver_source(self):
        frame = self._pages["drivers"]
        selection = frame.tree.selection()
        if not selection:
            messagebox.showwarning("Sürücü seçin", "Önce bir sürücü kaynağı seçin.")
            return
        key = frame.tree.item(selection[0], "tags")[0]
        source = next(source for source in DRIVER_SOURCES if source.key == key)
        webbrowser.open(source.official_url)
        frame.output.delete("1.0", "end")
        frame.output.insert("end", f"Resmi kaynak açıldı: {source.official_url}")

    def install_local_driver(self):
        path = filedialog.askopenfilename(
            title="Windows sürücü .inf dosyasını seçin",
            filetypes=(("Windows sürücüleri", "*.inf"), ("Tüm dosyalar", "*.*")),
        )
        if not path:
            return
        try:
            inf_path = validate_inf_file(path)
        except (FileNotFoundError, ValueError) as error:
            messagebox.showerror("Sürücü doğrulama hatası", str(error))
            return

        frame = self._pages["drivers"]
        frame.output.delete("1.0", "end")
        frame.output.insert(
            "end",
            f"{inf_path} kurulum için seçildi.\n"
            "Windows Yönetici onayı sonrası pnputil ile kurulacak.",
        )
        self.status.set("Sürücü paketi seçildi; Windows kurulum onayı bekleniyor")

        def task():
            try:
                result = self.runner.run(
                    "powershell",
                    (
                        "-NoProfile",
                        "-Command",
                        (
                            "$p=$args[0]; "
                            "Start-Process -FilePath pnputil.exe "
                            "-ArgumentList @('/add-driver',$p,'/install') "
                            "-Verb RunAs -Wait"
                        ),
                        str(inf_path),
                    ),
                    timeout=300,
                )
                text = result.stdout or result.stderr or "Sürücü kurulumu tamamlandı."
            except (ToolNotFoundError, TimeoutError) as error:
                text = str(error)
            self.after(0, lambda: frame.output.delete("1.0", "end"))
            self.after(0, lambda: frame.output.insert("end", text))
            self.after(0, lambda: self.status.set("Sürücü kurulum işlemi tamamlandı"))

        threading.Thread(target=task, daemon=True).start()

    def _add_action(self, frame: tk.Frame, label: str, command: tuple[str, tuple[str, ...]]):
        tool, arguments = command
        tk.Button(
            frame,
            text=label,
            command=lambda: self.run_action(tool, arguments),
            bg="#1e293b",
            fg="#e2e8f0",
            relief="flat",
            padx=14,
            pady=7,
        ).pack(anchor="w", pady=3)

    def run_action(self, tool: str, arguments: tuple[str, ...]):
        serial = self.selected_serial.get()
        if not serial and tool in {"adb", "fastboot"}:
            messagebox.showwarning("Cihaz seçin", "Önce Cihazlar sekmesinden bir cihaz seçin.")
            return
        selected = next(
            (device for device in self.devices if device.identifier == serial),
            None,
        )
        required_mode = {
            "adb": DeviceMode.ADB,
            "fastboot": DeviceMode.FASTBOOT,
        }.get(tool)
        if required_mode and (selected is None or selected.mode is not required_mode):
            messagebox.showwarning(
                "Bağlantı modu uyuşmuyor",
                f"Bu işlem için {required_mode.value} modunda bağlı cihaz seçin.",
            )
            return
        output = self._pages["console"].output
        output.delete("1.0", "end")
        self.status.set(f"{tool} komutu çalışıyor...")

        def task():
            try:
                result = self.runner.run(tool, ("-s", serial, *arguments))
                text = result.stdout or result.stderr or "Komut başarıyla tamamlandı."
                text += f"\n\nÇıkış kodu: {result.return_code} • Süre: {result.duration_ms} ms"
                self._record_operation(
                    f"{tool} komutu",
                    "Başarılı" if result.succeeded else "Başarısız",
                )
            except (ToolNotFoundError, TimeoutError) as error:
                text = str(error)
                self._record_operation(f"{tool} komutu", "Başarısız")
            self.after(0, lambda: output.insert("end", text))
            self.after(0, lambda: self.status.set("Komut tamamlandı"))

        threading.Thread(target=task, daemon=True).start()

    def show_plugins(self):
        frame = self._page("plugins", "Üretici Modülleri")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        columns = ("vendor", "capabilities", "notes")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        tree.heading("vendor", text="Üretici")
        tree.heading("capabilities", text="Desteklenen yetenekler")
        tree.heading("notes", text="Notlar")
        tree.column("vendor", width=150)
        tree.column("capabilities", width=360)
        tree.column("notes", width=430)
        tree.pack(fill="both", expand=True)

        for plugin in PLUGINS:
            tree.insert(
                "",
                "end",
                values=(
                    plugin.name,
                    ", ".join(capability.value for capability in plugin.capabilities),
                    plugin.notes,
                ),
            )

    def show_firmware(self):
        frame = self._page("firmware", "Firmware")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        tk.Label(
            frame,
            text="Firmware dosyasını inceleyin ve üreticinin yayımladığı SHA-256 ile doğrulayın. Bu sürüm cihaza yazılım yüklemez.",
            bg="#111827",
            fg="#94a3b8",
            wraplength=760,
            justify="left",
        ).pack(anchor="w")
        frame.expected_hash = tk.StringVar()
        tk.Label(
            frame,
            text="Üreticinin yayımladığı SHA-256 (isteğe bağlı):",
            bg="#111827",
            fg="#94a3b8",
        ).pack(anchor="w", pady=(14, 4))
        tk.Entry(
            frame,
            textvariable=frame.expected_hash,
            bg="#020617",
            fg="#f8fafc",
            insertbackground="#ffffff",
        ).pack(fill="x")

        tk.Button(
            frame,
            text="Firmware paketini seç",
            command=self.select_firmware,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w", pady=16)
        frame.package = tk.StringVar()
        tk.Label(
            frame,
            textvariable=frame.package,
            bg="#111827",
            fg="#cbd5e1",
            wraplength=760,
        ).pack(anchor="w")

    def select_firmware(self):
        path = filedialog.askopenfilename(
            title="Firmware paketini seçin",
            filetypes=(("Firmware paketleri", "*.zip *.img *.bin"), ("Tüm dosyalar", "*.*")),
        )
        if path:
            try:
                inspection = inspect_firmware(path)
            except (FileNotFoundError, ValueError) as error:
                messagebox.showerror("Firmware doğrulama hatası", str(error))
                return
            details = (
                f"{inspection.path}\n"
                f"Biçim: {inspection.format}\n"
                f"Boyut: {inspection.size_bytes} bayt\n"
                f"SHA-256: {inspection.sha256}"
            )
            expected_hash = self._pages["firmware"].expected_hash.get().strip().lower()
            if expected_hash:
                if len(expected_hash) != 64 or any(character not in "0123456789abcdef" for character in expected_hash):
                    messagebox.showerror("Hash biçimi geçersiz", "SHA-256 değeri 64 onaltılık karakter olmalıdır.")
                    self._record_operation("Firmware SHA-256 kontrolü", "Geçersiz hash biçimi")
                    return
                if expected_hash != inspection.sha256:
                    messagebox.showerror(
                        "Firmware doğrulaması başarısız",
                        "Dosyanın SHA-256 özeti üreticinin sağladığı değerle eşleşmiyor.",
                    )
                    self._record_operation("Firmware SHA-256 kontrolü", "Eşleşmedi")
                    return
                details += "\nÜretici SHA-256 eşleşmesi: doğrulandı"
            if inspection.entries:
                details += "\nİlk dosyalar:\n" + "\n".join(inspection.entries)
            if inspection.warnings:
                details += "\nUyarılar:\n" + "\n".join(inspection.warnings)
            self._pages["firmware"].package.set(details)
            self.status.set("Firmware paketi doğrulandı; üretici onay akışı bekleniyor")
            self._record_operation("Firmware dosya inceleme", "Tamamlandı")


def run():
    OldGsmToolsApp().mainloop()
