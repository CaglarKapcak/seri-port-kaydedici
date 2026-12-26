"""Arayüz duman testi (offscreen) + sahte cihazla uçtan uca deneme."""
import os, sys, threading, time
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "simulator"))
import pytest
pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from portiz.arayuz import AnaPencere, uygulama_olustur

EKRAN = os.environ.get("PORTIZ_EKRAN")


@pytest.fixture
def pencere():
    app = uygulama_olustur(); p = AnaPencere(); p.show()
    yield p
    p.close(); app.processEvents()


def bekle(sn):
    bit = time.time() + sn
    while time.time() < bit:
        QApplication.processEvents(); time.sleep(0.01)


def test_uctan_uca(pencere, tmp_path, monkeypatch):
    import simulator as sim
    threading.Thread(target=sim.calistir, kwargs=dict(port=5792, hz=60, bicim="etiket", sure=6), daemon=True).start()
    time.sleep(0.3)
    pencere.c_port.setEditText("socket://127.0.0.1:5792")
    pencere.baglan_kes(); assert pencere.okuyucu.acik
    yol = str(tmp_path / "k.csv")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (yol, ""))
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: None)
    pencere.kayit_degistir()
    bekle(1.5)
    assert pencere.tampon.toplam > 40
    assert pencere.tampon.adlar == ["sicaklik", "basinc", "testere"]
    assert pencere.tablo.rowCount() == 3
    pencere.e_gonder.setText("selam"); pencere.gonder(); bekle(0.4)
    assert "alindi: selam" in pencere.ham_metin.toPlainText()
    if EKRAN:
        os.makedirs(EKRAN, exist_ok=True); pencere.grab().save(os.path.join(EKRAN, "canli.png"))
    pencere.kayit_degistir()
    pencere.baglan_kes(); assert not pencere.okuyucu.acik
    # kaydı geri aç
    monkeypatch.setattr(QFileDialog, "getOpenFileName", lambda *a, **k: (yol, ""))
    pencere.csv_ac(); bekle(0.2)
    assert pencere.inceleme and pencere.tampon.toplam > 40
    # excel
    x = str(tmp_path / "k.xlsx")
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a, **k: (x, ""))
    pencere.excel_aktar(); assert os.path.getsize(x) > 0
    if EKRAN:
        pencere.grab().save(os.path.join(EKRAN, "inceleme.png"))


def test_olmayan_port_cokmez(pencere, monkeypatch):
    uyar = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a, **k: uyar.append(a[2]))
    pencere.c_port.setEditText("socket://127.0.0.1:1")
    pencere.baglan_kes()
    assert uyar and not pencere.okuyucu.acik
