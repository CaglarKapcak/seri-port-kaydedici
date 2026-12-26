"""Seri porttan gelen metin satırlarını (etiket, değer) çiftlerine çevirir.

Tanınan biçimler (otomatik):
  12.5                 tek sayı
  1.2,3.4,5.6          virgül / noktalı virgül / boşluk / sekme ile ayrılmış sayılar
  sicaklik:23.5 nem:40 etiket:değer çiftleri (Arduino Serial Plotter uyumlu)
  x=1.2, y=3.4         etiket=değer çiftleri
Ondalık ayırıcı olarak nokta ya da virgül kabul edilir (tek sayıda virgül yalnızca
başka ayırıcı yoksa ondalık sayılır).
"""
import re

_SAYI = r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?"
_CIFT = re.compile(r"([^\s,;:=]+)\s*[:=]\s*(" + _SAYI + r")")
_TEK = re.compile(r"^" + _SAYI + r"$")


def satir_ayristir(satir: str, ayirici: str | None = None):
    """Bir satırı [(etiket|None, değer), ...] listesine çevirir. Anlaşılamazsa boş liste döner.

    ayirici: None → otomatik; "," ";" " " "\\t" → o ayırıcıyla bölünür.
    """
    s = satir.strip()
    if not s:
        return []
    if ayirici is None:
        ciftler = _CIFT.findall(s)
        if ciftler:
            return [(ad, float(v)) for ad, v in ciftler]
        if ";" in s or "\t" in s:
            parcalar = re.split(r"[;\t]+", s)
        elif "," in s and " " in s.replace(", ", ","):
            parcalar = s.split()                       # "1,5 2,5" → boşlukla ayrılmış, virgül ondalık
        elif "," in s:
            parcalar = s.split(",")
            if len(parcalar) == 2 and all(re.fullmatch(r"\d*", x.strip()) for x in parcalar) and parcalar[1].strip():
                parcalar = [s]                          # "12,5" → tek sayı
        else:
            parcalar = s.split()
    else:
        parcalar = s.split(None if ayirici == " " else ayirici)
    sonuc = []
    for p in parcalar:
        p = p.strip().replace(",", ".") if p.count(",") == 1 and "." not in p else p.strip()
        if not _TEK.match(p):
            return []                                   # bir parça sayı değilse satırın tamamı geçersiz
        sonuc.append((None, float(p)))
    return sonuc
