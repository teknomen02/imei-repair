# Windows Kurulum Paketi

`OLD-GSM-Tools-Setup.exe`, Panda3D tabanlı 3D arayüze sahip uygulamayı ve aşağıdaki bileşenleri kurar:

- PyInstaller ile paketlenen OLD GSM Tools uygulaması ve program simgesi
- Panda3D gerçek zamanlı 3D motoru ve DirectGUI arayüzü
- Android SDK Platform Tools (`adb` ve `fastboot`)
- Google Android USB sürücüsü
- Microsoft Visual C++ x64 Redistributable
- Marka/işlemciye özel sürücüler için uygulama içindeki resmi kaynak kataloğu

## Build

Windows 10/11 x64 üzerinde:

1. Python 3.11+ ve [Inno Setup 6](https://jrsoftware.org/isdl.php) kurun.
2. `desktop` klasöründe aşağıdaki komutu çalıştırın:

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\build_windows.ps1
```

3. Çıktı: `desktop\dist-installer\OLD-GSM-Tools-Setup.exe`

GitHub Actions üzerinde aynı paket `Build Windows installer` iş akışıyla manuel
tetiklenebilir veya `v*` etiketiyle otomatik üretilir. Her çalıştırma Setup ve
SHA-256 dosyasını Actions artifact'ı olarak yükler. `v*` etiketiyle başlayan
çalıştırmalar ayrıca iki dosyayı GitHub Release varlığı olarak yayımlar.

Kurulum yönetici yetkisi ister. İnternet erişimi gerektiği için Platform Tools, Google USB sürücüsü ve VC++ çalışma zamanı resmi Microsoft/Google adreslerinden indirilir. Marka özel sürücü paketleri lisans ve dağıtım sınırlamaları nedeniyle kuruluma gömülmez; uygulama içindeki USB Sürücüleri bölümü üreticinin resmi kaynağına yönlendirir.
