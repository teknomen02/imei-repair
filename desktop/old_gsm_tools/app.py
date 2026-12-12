from __future__ import annotations

import threading
import tkinter as tk
import webbrowser
from tkinter import filedialog, messagebox, ttk

from .commands import CommandRunner, ToolNotFoundError
from .drivers import DRIVER_SOURCES, validate_inf_file
from .firmware import inspect_firmware
from .imei import validate_imei
from .models import Device
from .plugins import PLUGINS
from .safety import AuthorizedOperation


class OldGsmToolsApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("OLD GSM Tools")
        self.geometry("1120x720")
        self.minsize(900, 620)
        self.configure(bg="#111827")
        self.runner = CommandRunner()
        self.devices: list[Device] = []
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
            ("Cihazlar", self.show_devices),
            ("Tanılama", self.show_diagnostics),
            ("IMEI Kontrol", self.show_imei),
            ("ADB / Fastboot", self.show_console),
            ("Uygulamalar", self.show_apps),
            ("Servis Akışları", self.show_service_workflows),
            ("USB Sürücüleri", self.show_drivers),
            ("Üretici Modülleri", self.show_plugins),
            ("Firmware", self.show_firmware),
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
                pady=10,
                font=("Segoe UI", 10),
            ).pack(fill="x")

        self.content = tk.Frame(self, bg="#111827")
        self.content.grid(row=0, column=1, sticky="nsew")
        self.content.columnconfigure(0, weight=1)
        self.content.rowconfigure(0, weight=1)

        self._pages: dict[str, tk.Frame] = {}
        self.show_devices()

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

    def show_devices(self):
        frame = self._page("devices", "Cihazlar")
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

        columns = ("serial", "mode", "state")
        tree = ttk.Treeview(frame, columns=columns, show="headings", height=12)
        tree.heading("serial", text="Seri No")
        tree.heading("mode", text="Bağlantı")
        tree.heading("state", text="Durum")
        tree.column("serial", width=440)
        tree.column("mode", width=160)
        tree.column("state", width=160)
        tree.pack(fill="both", expand=True)
        tree.bind("<<TreeviewSelect>>", lambda _event: self._select_device(tree))
        frame.tree = tree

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
        frame = self._pages["devices"]
        frame.tree.delete(*frame.tree.get_children())
        for device in devices:
            frame.tree.insert(
                "",
                "end",
                values=(device.identifier, device.mode.value, device.state),
            )
        self.status.set(f"{len(devices)} cihaz bulundu")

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
            ("Android sürümü", ("getprop", "ro.build.version.release")),
            ("Güvenlik yaması", ("getprop", "ro.build.version.security_patch")),
            ("Bootloader", ("getprop", "ro.bootloader")),
            ("IMEI", ("getprop", "persist.radio.imei")),
        )

        def task():
            lines = []
            for label, command in commands:
                result = self.runner.adb_shell(serial, command)
                lines.append(f"{label}: {result.stdout or result.stderr or 'Bulunamadı'}")
            self.after(0, lambda: output.insert("end", "\n".join(lines)))
            self.after(0, lambda: self.status.set("Tanılama tamamlandı"))

        threading.Thread(target=task, daemon=True).start()

    def show_imei(self):
        frame = self._page("imei", "IMEI Kontrol")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        tk.Label(
            frame,
            text="IMEI biçimini ve Luhn kontrol toplamını doğrular. Bu araç IMEI değiştirmez.",
            bg="#111827",
            fg="#94a3b8",
        ).pack(anchor="w")

        entry = tk.Entry(frame, bg="#020617", fg="#f8fafc", insertbackground="#ffffff")
        entry.pack(fill="x", pady=(18, 10), ipady=8)
        result = tk.StringVar()
        tk.Button(
            frame,
            text="Doğrula",
            command=lambda: self._validate_imei(entry.get(), result),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w")
        tk.Label(
            frame,
            textvariable=result,
            bg="#111827",
            fg="#cbd5e1",
            pady=12,
        ).pack(anchor="w")

    @staticmethod
    def _validate_imei(value: str, result: tk.StringVar):
        validation = validate_imei(value)
        result.set(f"{validation.normalized}: {validation.message}")

    def show_console(self):
        frame = self._page("console", "ADB / Fastboot")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        self._add_action(frame, "ADB cihazlarını listele", ("adb", ("devices", "-l")))
        self._add_action(frame, "Fastboot cihazlarını listele", ("fastboot", ("devices", "-l")))
        self._add_action(frame, "ADB bağlantı durumunu göster", ("adb", ("get-state",)))
        self._add_action(frame, "Fastboot değişkenlerini göster", ("fastboot", ("getvar", "all")))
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
            text="Yalnızca kullanıcı uygulamalarını envanterler; sistem uygulaması kaldırma veya devre dışı bırakma yapmaz.",
            bg="#111827",
            fg="#94a3b8",
            wraplength=760,
            justify="left",
        ).pack(anchor="w")
        tk.Button(
            frame,
            text="Kullanıcı Uygulamalarını Listele",
            command=self.list_user_apps,
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w", pady=16)
        output = tk.Text(frame, bg="#020617", fg="#dbeafe", insertbackground="#ffffff")
        output.pack(fill="both", expand=True)
        frame.output = output

    def list_user_apps(self):
        serial = self.selected_serial.get()
        if not serial:
            messagebox.showwarning("Cihaz seçin", "Önce Cihazlar sekmesinden bir cihaz seçin.")
            return
        output = self._pages["apps"].output
        output.delete("1.0", "end")
        self.status.set("Uygulama envanteri oluşturuluyor...")

        def task():
            result = self.runner.adb_shell(serial, ("pm", "list", "packages", "-3"))
            text = result.stdout or result.stderr or "Kullanıcı uygulaması bulunamadı."
            self.after(0, lambda: output.insert("end", text))
            self.after(0, lambda: self.status.set("Uygulama envanteri tamamlandı"))

        threading.Thread(target=task, daemon=True).start()

    def show_service_workflows(self):
        frame = self._page("service", "Yetkili Servis Akışları")
        if getattr(frame, "_initialized", False):
            return
        frame._initialized = True

        tk.Label(
            frame,
            text=(
                "FRP, ekran kilidi, hesap kilidi, bootloader, bölüm yazma, root ve IMEI "
                "onarımlarının yalnızca cihaz sahibi doğrulaması ve üretici servis araçlarıyla "
                "gerçekleştirilebileceği güvenli iş akışı."
            ),
            bg="#111827",
            fg="#94a3b8",
            wraplength=760,
            justify="left",
        ).pack(anchor="w")

        frame.owner_confirmed = tk.BooleanVar()
        frame.official_tool_confirmed = tk.BooleanVar()
        tk.Checkbutton(
            frame,
            text="Cihazın sahibi olduğumu veya yazılı yetki aldığımı onaylıyorum.",
            variable=frame.owner_confirmed,
            bg="#111827",
            fg="#e2e8f0",
            selectcolor="#020617",
            activebackground="#111827",
            activeforeground="#ffffff",
        ).pack(anchor="w", pady=(18, 5))
        tk.Checkbutton(
            frame,
            text="Üretici tarafından desteklenen resmi araçları kullanacağımı onaylıyorum.",
            variable=frame.official_tool_confirmed,
            bg="#111827",
            fg="#e2e8f0",
            selectcolor="#020617",
            activebackground="#111827",
            activeforeground="#ffffff",
        ).pack(anchor="w")

        result = tk.StringVar()
        tk.Button(
            frame,
            text="Yetki Durumunu Kontrol Et",
            command=lambda: self._check_authorization(frame, result),
            bg="#2563eb",
            fg="#ffffff",
            relief="flat",
            padx=18,
            pady=8,
        ).pack(anchor="w", pady=16)
        tk.Label(frame, textvariable=result, bg="#111827", fg="#cbd5e1").pack(anchor="w")

    @staticmethod
    def _check_authorization(frame: tk.Frame, result: tk.StringVar):
        operation = AuthorizedOperation(
            "Yetkili servis işlemi",
            accepted=True,
            owner_confirmed=frame.owner_confirmed.get(),
            official_tool_confirmed=frame.official_tool_confirmed.get(),
        )
        result.set("Yetki doğrulandı." if operation.allowed else operation.rejection_reason)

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
        output = self._pages["console"].output
        output.delete("1.0", "end")
        self.status.set(f"{tool} komutu çalışıyor...")

        def task():
            try:
                result = self.runner.run(tool, ("-s", serial, *arguments))
                text = result.stdout or result.stderr or "Komut başarıyla tamamlandı."
                text += f"\n\nÇıkış kodu: {result.return_code} • Süre: {result.duration_ms} ms"
            except (ToolNotFoundError, TimeoutError) as error:
                text = str(error)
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
            text="Firmware yükleme işlemleri, cihazın ve yazılım paketinin sahiplik doğrulamasından sonra yapılır.",
            bg="#111827",
            fg="#94a3b8",
            wraplength=760,
            justify="left",
        ).pack(anchor="w")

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
                f"Boyut: {inspection.size_bytes} bayt"
            )
            if inspection.entries:
                details += "\nİlk dosyalar:\n" + "\n".join(inspection.entries)
            if inspection.warnings:
                details += "\nUyarılar:\n" + "\n".join(inspection.warnings)
            self._pages["firmware"].package.set(details)
            self.status.set("Firmware paketi doğrulandı; üretici onay akışı bekleniyor")


def run():
    OldGsmToolsApp().mainloop()
