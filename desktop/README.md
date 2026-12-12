# OLD GSM Tools

Windows için özgün, eklenti tabanlı GSM tanılama ve cihaz yönetim istemcisi.

## Kurulum

Windows 10/11 x64 için `OLD-GSM-Tools-Setup.exe` dosyasını çalıştırın. Kurulum,
Python çalışma zamanı, Android SDK Platform Tools, Google USB sürücüsü ve
Microsoft Visual C++ Redistributable bileşenlerini otomatik olarak kurar.
Paket üretimi için [kurulum geliştirme talimatlarını](./installer/README.md) izleyin.

## Kaynak Koddan Başlangıç

1. Python 3.11 veya üzerini kurun.
2. Android SDK Platform Tools'u yükleyip `adb` ile `fastboot` komutlarını PATH'e ekleyin.
3. USB Sürücüleri bölümünden cihazın markasını/işlemcisini seçip resmi sürücü kaynağını açın.
4. Yerel `.inf` sürücü paketini seçerek Windows yönetici onayıyla kurun.
5. Uygulamayı başlatın:

```powershell
python -m old_gsm_tools
```

## Kapsam

- ADB ve Fastboot cihaz keşfi
- Salt okunur cihaz tanılama
- IMEI biçimi ve kontrol toplamı doğrulama
- ADB/Fastboot komut çalıştırma
- MediaTek, Qualcomm, Samsung, Huawei ve Xiaomi eklenti kayıtları
- Firmware paketi seçimi için doğrulama akışı
- Üretici ve işlemci destek matrisi
- Kullanıcı uygulaması envanteri
- Yetki doğrulamalı servis iş akışı
- Android, MediaTek, Qualcomm, Unisoc, Samsung, Huawei, Xiaomi, OPPO, Realme ve Vivo USB sürücü kataloğu
- IMEI biçimi doğrulama için genişletilebilir işlev noktası

## Güvenlik sınırı

Bu sürüm kilit aşma, FRP atlatma, yetkisiz IMEI değişikliği, kullanıcı izni olmadan hesap kilidi kaldırma veya sahiplik doğrulaması yapılmamış cihazlarda firmware yükleme işlemlerini gerçekleştirmez. Hassas işlemler yalnızca cihaz sahibinin açık izniyle üreticinin resmi araçları ve servis akışlarıyla yapılmalıdır.

## Test

```powershell
python -m unittest discover -s tests
```
