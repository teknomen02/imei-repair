# OLD GSM Tools

Sürüm 0.2.0, Panda3D gerçek zamanlı 3D arayüzüyle çalışan Windows GSM tanılama
ve cihaz yönetim istemcisidir.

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

- Türkçe servis menüsü: Ana Sayfa, Cihaz Bilgileri, IMEI TOOL, ADB, Fastboot, NVRAM/QCN yedek katalogları, Qualcomm/MediaTek servis bilgi sayfaları, tanılama, işlem geçmişi ve ayarlar
- ADB ve Fastboot cihaz keşfi
- Salt okunur cihaz tanılama
- IMEI biçimi ve kontrol toplamı doğrulama
- Çift SIM için yerel IMEI biçim doğrulama; değerler maskelenir ve saklanmaz
- Ana menüde IMEI TOOL: ADB'nin sunduğu sabit Android özelliklerinden salt okunur IMEI algılama, durum ve bütünlük kontrolü
- Qualcomm/MediaTek işlemci tanıma ve resmi servis yönlendirmesi
- Orijinal IMEI onarımı için üretici/yetkili servis bağlantıları
- ADB servis sayfasında bağlantı durumu, temel Android bilgileri, pil/depolama sorguları ve yeniden başlatma seçenekleri
- Fastboot servis sayfasında ürün, slot ve bootloader durumunu salt okunur sorgulama
- ADB üzerinden pil, depolama ve temel modem/Android bilgileriyle tanı raporu dışa aktarma
- Fastboot ürün, aktif slot ve bootloader durumunu salt okunur sorgulama
- Windows `pnputil` ile bağlı USB sürücü envanteri
- ADB/Fastboot keşfinde mevcut ürün ve model metaverisini görüntüleme
- MediaTek, Qualcomm, Samsung, Huawei ve Xiaomi eklenti kayıtları
- Firmware paketi seçimi için doğrulama akışı
- Üreticinin yayımladığı SHA-256 ile firmware dosyası doğrulama
- Resmi Google ve üretici hesap/cihaz kurtarma sayfalarına yönlendirme
- Resmi araçlarla oluşturulmuş QCN/NV/bölüm yedekleri için yerel SHA-256 bütünlük kataloğu
- Son 500 güvenli işlemi cihaz seri numarası ve IMEI olmadan kaydeden yerel geçmiş
- Qualcomm ve MediaTek için güvenli tanılama ve resmi destek kaynakları
- Üretici ve işlemci destek matrisi
- Kullanıcı uygulaması envanteri, onaylı APK yükleme ve yalnızca listelenen kullanıcı uygulamasını kaldırma
- Resmi hesap/cihaz kurtarma yönlendirmesi
- Android, MediaTek, Qualcomm, Unisoc, Samsung, Huawei, Xiaomi, OPPO, Realme ve Vivo USB sürücü kataloğu
- IMEI biçimi doğrulama için genişletilebilir işlev noktası

## Güvenlik sınırı

Bu sürüm FRP/ekran/hesap kilidi aşma, IMEI/NV değiştirme, cihazdan QCN/NV çekme, yedek geri yükleme, bölüm yazma, root veya cihaza firmware yükleme işlemlerini gerçekleştirmez. Yedek kataloğu mevcut yedek dosyasını yalnızca okur, SHA-256 özetini ve yolunu yerel kayda ekler. Hesap ve cihaz kurtarma için resmi kaynaklara yönlendirir.

IMEI TOOL yalnızca ADB ile erişilebilen standart Android özelliklerini okur; üreticiye ve Android sürümüne göre bu özellikler gizli olabilir. Böyle bir durumda uygulama açıkça desteklenmediğini bildirir ve yetkili servis bağlantısı sunar. Tam IMEI gösterimi varsayılan olarak kapalıdır; IMEI değerleri işlem geçmişine yazılmaz.

## Test

```powershell
python -m unittest discover -s tests
```
