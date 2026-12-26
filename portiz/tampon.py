"""Canlı grafik için kayan veri tamponu ve istatistikler."""
import math
from collections import deque

import numpy as np


class Tampon:
    def __init__(self, en_cok=200000):
        self.en_cok = en_cok
        self.temizle()

    def temizle(self):
        self.t = deque(maxlen=self.en_cok)
        self.kanallar: list[deque] = []
        self.adlar: list[str] = []
        self.toplam = 0                      # alınan toplam satır sayısı (kayan pencereden bağımsız)

    def _kanal(self, ad):
        if ad in self.adlar:
            return self.adlar.index(ad)
        self.adlar.append(ad)
        self.kanallar.append(deque([math.nan] * len(self.t), maxlen=self.en_cok))   # geç gelen kanalı geriye nan ile doldur
        return len(self.adlar) - 1

    def ekle(self, zaman, ciftler):
        """ciftler: [(etiket|None, değer)]. Etiket yoksa 'kanal<sıra>' adı verilir."""
        gelen = {}
        for i, (ad, v) in enumerate(ciftler):
            gelen[self._kanal(ad or f"kanal{i + 1}")] = v
        self.t.append(zaman)
        for k, kanal in enumerate(self.kanallar):
            kanal.append(gelen.get(k, math.nan))
        self.toplam += 1

    def zaman(self):
        return np.fromiter(self.t, float, len(self.t))

    def dizi(self, k):
        return np.fromiter(self.kanallar[k], float, len(self.kanallar[k]))

    def istatistik(self, k):
        """(adet, min, maks, ortalama, son) — nan değerler yok sayılır."""
        d = self.dizi(k)
        d = d[~np.isnan(d)]
        if d.size == 0:
            return 0, math.nan, math.nan, math.nan, math.nan
        return int(d.size), float(d.min()), float(d.max()), float(d.mean()), float(d[-1])

    def ornekleme_hizi(self, n=50):
        """Son n örnekten Hz cinsinden örnekleme hızı."""
        if len(self.t) < 2:
            return 0.0
        z = list(self.t)[-n:]
        dt = z[-1] - z[0]
        return (len(z) - 1) / dt if dt > 0 else 0.0
