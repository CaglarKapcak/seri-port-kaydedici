import math, os, sys, threading, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "simulator"))
import pytest
from portiz.ayristirici import satir_ayristir as ay
from portiz.kayit import CsvKaydedici, csv_oku, excel_yaz
from portiz.tampon import Tampon
from portiz.okuyucu import SeriOkuyucu


@pytest.mark.parametrize("satir,beklenen", [
    ("12.5", [12.5]), ("  -3 ", [-3.0]), ("1e3", [1000.0]),
    ("1.2,3.4,5.6", [1.2, 3.4, 5.6]), ("1 2 3", [1, 2, 3]), ("1\t2\t3", [1, 2, 3]), ("1;2;3", [1, 2, 3]),
    ("12,5", [12.5]), ("1,5 2,5", [1.5, 2.5]), ("1, 2, 3", [1, 2, 3]),
])
def test_sayilar(satir, beklenen):
    assert [v for _, v in ay(satir)] == pytest.approx(beklenen)

def test_etiketli():
    assert ay("sicaklik:23.5 nem:40") == [("sicaklik", 23.5), ("nem", 40.0)]
    assert ay("x=1.2, y=-3.4") == [("x", 1.2), ("y", -3.4)]

@pytest.mark.parametrize("satir", ["", "   ", "merhaba", "1 abc 3", "# yorum 5x", "OK"])
def test_gecersiz(satir):
    assert ay(satir) == []

def test_elle_ayirici():
    assert [v for _, v in ay("1|2", "|")] == [1, 2]
    assert [v for _, v in ay("1 2  3", " ")] == [1, 2, 3]

def test_tampon_kanallar_ve_istatistik():
    t = Tampon()
    t.ekle(0.0, [(None, 1.0), (None, 10.0)])
    t.ekle(0.5, [(None, 3.0), (None, 20.0)])
    t.ekle(1.0, [(None, 5.0), (None, 30.0), (None, 7.0)])      # üçüncü kanal sonradan geldi
    assert t.adlar == ["kanal1", "kanal2", "kanal3"]
    assert t.istatistik(0) == (3, 1.0, 5.0, 3.0, 5.0)
    assert math.isnan(t.dizi(2)[0]) and t.dizi(2)[2] == 7.0
    assert t.ornekleme_hizi() == pytest.approx(2.0)
    t2 = Tampon(en_cok=5)
    for i in range(20):
        t2.ekle(i, [("a", i)])
    assert len(t2.t) == 5 and t2.toplam == 20

def test_csv_gidis_donus_ve_excel(tmp_path):
    k = CsvKaydedici(); yol = str(tmp_path / "k.csv")
    k.baslat(yol, ["sicaklik", "nem"])
    k.ekle(100.0, [20.5, 40.0]); k.ekle(100.5, [21.0]); k.ekle(101.0, [22.0, 41.0, 9.0])
    k.durdur()
    adlar, t, veri = csv_oku(yol)
    assert adlar == ["sicaklik", "nem"] and t == [0.0, 0.5, 1.0]
    assert veri[0] == [20.5, 21.0, 22.0] and math.isnan(veri[1][1])
    x = str(tmp_path / "k.xlsx"); excel_yaz(x, adlar, t, veri)
    from openpyxl import load_workbook
    ws = load_workbook(x)["Veri"]
    assert ws.max_row == 4 and ws["B2"].value == 20.5

def test_okuyucu_sahte_cihazla():
    import simulator as sim
    sonuc, hatalar = [], []
    th = threading.Thread(target=sim.calistir, kwargs=dict(port=5791, hz=100, bicim="etiket", sure=2.5), daemon=True)
    th.start(); time.sleep(0.3)
    o = SeriOkuyucu(lambda s, z: sonuc.append((s, z)), hatalar.append)
    o.ac("socket://127.0.0.1:5791")
    time.sleep(0.8)
    o.yaz(b"merhaba\n"); time.sleep(0.3)
    o.kapat()
    assert not hatalar
    assert len(sonuc) > 30
    assert all(ay(s) for s, _ in sonuc if not s.startswith("#"))
    assert any("alindi: merhaba" in s for s, _ in sonuc)
    assert ay(sonuc[0][0])[0][0] == "sicaklik"
