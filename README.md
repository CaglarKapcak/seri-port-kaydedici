<p align="center"><img src="assets/logo.png" width="120" alt="PortIz"></p>

# PortIz — Seri Port Kaydedici ve Canlı Grafik

Seri porttan (USB-UART, Arduino, ESP32, RS-232 dönüştürücü…) gelen veriyi canlı grafikte gösterir,
zaman damgalı CSV'ye kaydeder, Excel'e aktarır. Python + PySide6 + pyqtgraph.

![PortIz](docs/ekran.png)

## Özellikler
- Port tarama, baud / veri biti / parite / stop biti ayarı; `COM3` ya da `socket://host:port` adresi
- Satır biçimini otomatik tanır: `12.5` · `1,2,3` · `1 2 3` · `1;2;3` · `sicaklik:23.5 nem:40` · `x=1.2, y=3.4`
  (ayırıcı elle de seçilebilir; ondalık nokta ya da virgül)
- Çok kanallı canlı grafik, kayan zaman penceresi, durdur/devam, otomatik ölçek, imleçle değer okuma
- Kanal bazında son / min / maks / ortalama ve örnekleme hızı
- Zaman damgalı CSV kaydı, kaydı grafikte yeniden açma, Excel'e aktarma
- Porta komut gönderme (satır sonu seçilebilir), ham veri penceresi
- Kablo çekilirse uyarır, uygulama çökmez

## Kurulum ve çalıştırma
    python -m pip install -r requirements.txt
    python -m portiz

## Donanımsız deneme
    python simulator/simulator.py --biçim etiket --hz 50
PortIz'de port olarak `socket://localhost:5555` yazıp **Bağlan**'a basın.
Biçimler: `virgul`, `bosluk`, `etiket`.

## Test
    python -m pip install pytest
    python -m pytest tests -q
Ayrıştırıcı, tampon, CSV/Excel ve sahte cihazla uçtan uca arayüz akışı test edilir.

## Lisans
MIT
