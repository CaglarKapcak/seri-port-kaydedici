"""Zaman damgalı CSV kaydı, CSV'yi geri okuma ve Excel dışa aktarma."""
import csv
import threading
from datetime import datetime


class CsvKaydedici:
    def __init__(self):
        self._f = None
        self._w = None
        self.kilit = threading.Lock()
        self.yol = None
        self.adet = 0
        self._t0 = None
        self._kanal_sayisi = 0

    @property
    def aktif(self):
        return self._f is not None

    def baslat(self, yol, kanal_adlari=None):
        self.durdur()
        self._f = open(yol, "w", newline="", encoding="utf-8-sig")
        self._w = csv.writer(self._f, delimiter=";")
        self.yol, self.adet, self._t0 = yol, 0, None
        self._adlar = list(kanal_adlari or [])
        self._baslik_yazildi = False

    def ekle(self, zaman, degerler):
        """zaman: epoch saniye. degerler: float listesi."""
        with self.kilit:
            if not self._f:
                return
            if self._t0 is None:
                self._t0 = zaman
            if not self._baslik_yazildi:
                adlar = (self._adlar + [f"kanal{i + 1}" for i in range(len(self._adlar), len(degerler))])[:len(degerler)]
                self._w.writerow(["zaman", "t_s"] + adlar)
                self._kanal_sayisi, self._baslik_yazildi = len(degerler), True
            d = list(degerler)[:self._kanal_sayisi]
            d = [("" if v != v else v) for v in d] + [""] * (self._kanal_sayisi - len(d))
            self._w.writerow([datetime.fromtimestamp(zaman).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
                              f"{zaman - self._t0:.3f}"] + d)
            self.adet += 1

    def durdur(self):
        with self.kilit:
            if self._f:
                self._f.close()
            self._f = self._w = None


def csv_oku(yol):
    """(kanal_adlari, t_s listesi, [kanal listeleri]) döndürür. Boş hücre → nan."""
    with open(yol, newline="", encoding="utf-8-sig") as f:
        okuyucu = csv.reader(f, delimiter=";")
        baslik = next(okuyucu)
        adlar = baslik[2:]
        t, veri = [], [[] for _ in adlar]
        for satir in okuyucu:
            if len(satir) < 2:
                continue
            t.append(float(satir[1]))
            for i in range(len(adlar)):
                h = satir[2 + i] if 2 + i < len(satir) else ""
                veri[i].append(float(h) if h not in ("", None) else float("nan"))
    return adlar, t, veri


def excel_yaz(yol, adlar, t, veri):
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill
    wb = Workbook(); ws = wb.active; ws.title = "Veri"
    ws.append(["t (s)"] + list(adlar))
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="0F766E")
    for i, ti in enumerate(t):
        ws.append([ti] + [None if v[i] != v[i] else v[i] for v in veri])
    ws.freeze_panes = "A2"
    for col in ws.columns:
        ws.column_dimensions[col[0].column_letter].width = 14
    ozet = wb.create_sheet("Özet")
    ozet.append(["Kanal", "Adet", "Min", "Maks", "Ortalama"])
    for ad, v in zip(adlar, veri):
        gecerli = [x for x in v if x == x]
        if gecerli:
            ozet.append([ad, len(gecerli), min(gecerli), max(gecerli), sum(gecerli) / len(gecerli)])
    wb.save(yol)
