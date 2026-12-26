"""PortIz arayüzü: bağlantı çubuğu, canlı grafik, istatistik tablosu, ham veri ve gönderme."""
import math
import time
from datetime import datetime

import numpy as np
import os as _os
_os.environ.setdefault("PYQTGRAPH_QT_LIB", "PySide6")      # sistemde PyQt de kuruluysa pyqtgraph yanlış bağlamayı seçmesin
import pyqtgraph as pg
from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor
from PySide6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFileDialog, QGroupBox, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QMainWindow, QMessageBox, QPlainTextEdit, QPushButton,
                               QSplitter, QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget, QAbstractItemView)

from . import __version__, kayit
from .ayristirici import satir_ayristir
from .okuyucu import PARITE, SATIR_SONU, SeriOkuyucu, portlari_tara
from .tampon import Tampon

RENKLER = ["#0f766e", "#e11d48", "#2563eb", "#d97706", "#7c3aed", "#059669", "#db2777", "#475569"]
AYIRICILAR = {"Otomatik": None, "Virgül": ",", "Noktalı virgül": ";", "Boşluk": " ", "Sekme": "\t"}
STIL = """
QWidget { font-size: 13px; }
QPushButton { padding: 6px 14px; }
QPushButton#birincil { background: #0f766e; color: white; border-radius: 4px; }
QPushButton#birincil:hover { background: #14958a; }
QPushButton#tehlike { background: #b3261e; color: white; border-radius: 4px; }
QHeaderView::section { background: #134e4a; color: white; padding: 5px; border: 0; font-weight: 600; }
QGroupBox { font-weight: 600; margin-top: 10px; }
QGroupBox::title { subcontrol-origin: margin; left: 10px; padding: 0 4px; }
"""


class Kopru(QObject):
    """Okuma iş parçacığından arayüz iş parçacığına güvenli aktarım."""
    satir = Signal(str, float)
    ham = Signal(bytes)
    hata = Signal(str)


def uygulama_olustur():
    app = QApplication.instance()
    if app is None:                                            # stil yalnızca ilk kurulumda uygulanır
        app = QApplication([])
        app.setStyle("Fusion"); app.setStyleSheet(STIL)
        pg.setConfigOptions(antialias=True, background="w", foreground="#334155")
    return app


def bicim(v):
    return "—" if v is None or (isinstance(v, float) and math.isnan(v)) else f"{v:.4g}"


class AnaPencere(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"PortIz — Seri Port Kaydedici  v{__version__}")
        self.resize(1300, 780)
        self.tampon, self.kaydedici = Tampon(), kayit.CsvKaydedici()
        self.kopru = Kopru()
        self.okuyucu = SeriOkuyucu(lambda s, z: self.kopru.satir.emit(s, z), self.kopru.hata.emit,
                                   lambda b: self.kopru.ham.emit(b))
        self.kopru.satir.connect(self.satir_geldi); self.kopru.hata.connect(self.hata_geldi)
        self.kopru.ham.connect(self.ham_geldi)
        self.duraklat = False
        self.t0 = None
        self.inceleme = False
        self.egriler = []
        self.gecersiz = 0

        self._baglanti_cubugu_kur()
        self._govde_kur()
        self._menu_kur()
        self.l_durum = QLabel("Bağlı değil"); self.statusBar().addWidget(self.l_durum)
        self.l_kayit = QLabel(""); self.statusBar().addPermanentWidget(self.l_kayit)
        self.zamanlayici = QTimer(self); self.zamanlayici.timeout.connect(self.cizimi_yenile); self.zamanlayici.start(40)
        self.portlari_yenile()

    # ---------------------------------------------------------------- kurulum
    def _baglanti_cubugu_kur(self):
        self.c_port = QComboBox(); self.c_port.setEditable(True); self.c_port.setMinimumWidth(260)
        self.c_port.lineEdit().setPlaceholderText("COM3  veya  socket://localhost:5555")
        b_yenile = QPushButton("Yenile"); b_yenile.clicked.connect(self.portlari_yenile)
        self.c_baud = QComboBox(); self.c_baud.setEditable(True)
        self.c_baud.addItems(["300", "1200", "2400", "4800", "9600", "19200", "38400", "57600", "115200", "230400", "460800", "921600"])
        self.c_baud.setCurrentText("115200")
        self.c_bit = QComboBox(); self.c_bit.addItems(["8", "7", "6", "5"])
        self.c_parite = QComboBox(); self.c_parite.addItems(list(PARITE))
        self.c_stop = QComboBox(); self.c_stop.addItems(["1", "2"])
        self.b_baglan = QPushButton("Bağlan"); self.b_baglan.setObjectName("birincil"); self.b_baglan.clicked.connect(self.baglan_kes)
        self.cubuk = QWidget(); l = QHBoxLayout(self.cubuk); l.setContentsMargins(8, 8, 8, 0)
        for ad, w in (("Port:", self.c_port), (None, b_yenile), ("Baud:", self.c_baud), ("Veri biti:", self.c_bit),
                      ("Parite:", self.c_parite), ("Stop:", self.c_stop)):
            if ad:
                l.addWidget(QLabel(ad))
            l.addWidget(w)
        l.addWidget(self.b_baglan); l.addStretch()

    def _govde_kur(self):
        self.grafik = pg.PlotWidget()
        self.grafik.showGrid(x=True, y=True, alpha=0.25)
        self.grafik.setLabel("bottom", "Zaman", units="s")
        self.legend = self.grafik.addLegend(offset=(10, 10))
        self.cizgi_v = pg.InfiniteLine(angle=90, movable=False, pen=pg.mkPen("#94a3b8", style=Qt.DashLine))
        self.grafik.addItem(self.cizgi_v, ignoreBounds=True); self.cizgi_v.hide()
        self.l_imlec = QLabel(""); self.l_imlec.setStyleSheet("color:#475569")
        self.grafik.scene().sigMouseMoved.connect(self.imlec_hareketi)

        self.s_pencere = QDoubleSpinBox(); self.s_pencere.setRange(1, 3600); self.s_pencere.setValue(20); self.s_pencere.setSuffix(" s")
        self.k_oto = QCheckBox("Otomatik ölçek"); self.k_oto.setChecked(True)
        self.b_duraklat = QPushButton("Durdur"); self.b_duraklat.clicked.connect(self.duraklat_degistir)
        b_temiz = QPushButton("Temizle"); b_temiz.clicked.connect(self.temizle)
        self.c_ayirici = QComboBox(); self.c_ayirici.addItems(list(AYIRICILAR))
        kontrol = QHBoxLayout()
        for ad, w in (("Pencere:", self.s_pencere), (None, self.k_oto), (None, self.b_duraklat), (None, b_temiz),
                      ("Ayırıcı:", self.c_ayirici)):
            if ad:
                kontrol.addWidget(QLabel(ad))
            kontrol.addWidget(w)
        kontrol.addStretch(); kontrol.addWidget(self.l_imlec)
        sol = QWidget(); sl = QVBoxLayout(sol); sl.setContentsMargins(0, 0, 0, 0)
        sl.addWidget(self.grafik, 1); sl.addLayout(kontrol)

        self.tablo = QTableWidget(0, 6)
        self.tablo.setHorizontalHeaderLabels(["Göster", "Kanal", "Son", "Min", "Maks", "Ort."])
        self.tablo.verticalHeader().setVisible(False)
        self.tablo.setEditTriggers(QAbstractItemView.NoEditTriggers); self.tablo.setSelectionMode(QAbstractItemView.NoSelection)
        self.tablo.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        self.tablo.horizontalHeader().setStretchLastSection(True)
        self.tablo.cellChanged.connect(lambda *_: self.gorunurluk_uygula())
        self.l_hiz = QLabel("Örnekleme: —"); self.l_say = QLabel("Satır: 0")
        kutu = QGroupBox("Kanallar ve istatistik"); kl = QVBoxLayout(kutu)
        kl.addWidget(self.tablo); kl.addWidget(self.l_hiz); kl.addWidget(self.l_say)
        ust = QSplitter(Qt.Horizontal); ust.addWidget(sol); ust.addWidget(kutu); ust.setSizes([900, 400])

        self.ham_metin = QPlainTextEdit(); self.ham_metin.setReadOnly(True); self.ham_metin.setMaximumBlockCount(3000)
        self.ham_metin.setStyleSheet("font-family: Consolas, monospace; font-size: 12px;")
        self.e_gonder = QLineEdit(); self.e_gonder.setPlaceholderText("Porta gönderilecek komut…"); self.e_gonder.returnPressed.connect(self.gonder)
        self.c_sonu = QComboBox(); self.c_sonu.addItems(list(SATIR_SONU)); self.c_sonu.setCurrentText("\\r\\n")
        b_gonder = QPushButton("Gönder"); b_gonder.clicked.connect(self.gonder)
        alt = QWidget(); al = QVBoxLayout(alt); al.setContentsMargins(0, 0, 0, 0)
        g = QHBoxLayout(); g.addWidget(self.e_gonder, 1); g.addWidget(QLabel("Satır sonu:")); g.addWidget(self.c_sonu); g.addWidget(b_gonder)
        al.addWidget(QLabel("Ham veri")); al.addWidget(self.ham_metin, 1); al.addLayout(g)

        bol = QSplitter(Qt.Vertical); bol.addWidget(ust); bol.addWidget(alt); bol.setSizes([560, 190])
        merkez = QWidget(); ml = QVBoxLayout(merkez); ml.setContentsMargins(0, 0, 0, 0)
        ml.addWidget(self.cubuk); ml.addWidget(bol, 1)
        self.setCentralWidget(merkez)

    def _menu_kur(self):
        m = self.menuBar().addMenu("&Dosya")
        self.a_kayit = QAction("Kaydı başlat…", self); self.a_kayit.triggered.connect(self.kayit_degistir); m.addAction(self.a_kayit)
        a = QAction("CSV dosyasını grafikte aç…", self); a.triggered.connect(self.csv_ac); m.addAction(a)
        a = QAction("Tampondaki veriyi Excel'e aktar…", self); a.triggered.connect(self.excel_aktar); m.addAction(a)
        m.addSeparator()
        a = QAction("Çıkış", self); a.triggered.connect(self.close); m.addAction(a)
        y = self.menuBar().addMenu("&Yardım")
        a = QAction("Hakkında", self); a.triggered.connect(lambda: QMessageBox.about(
            self, "Hakkında", f"PortIz v{__version__}\nSeri porttan gelen veriyi canlı grafikte gösterir, CSV/Excel'e kaydeder.\n\n"
            "Desteklenen satır biçimleri: 12.5 · 1,2,3 · 1 2 3 · sicaklik:23.5 nem:40 · x=1.2"))
        y.addAction(a)

    # ------------------------------------------------------------- bağlantı
    def portlari_yenile(self):
        simdi = self.c_port.currentText()
        self.c_port.clear()
        for aygit, aciklama in portlari_tara():
            self.c_port.addItem(f"{aygit}", aygit); self.c_port.setItemData(self.c_port.count() - 1, aciklama, Qt.ToolTipRole)
        if simdi:
            self.c_port.setEditText(simdi)

    def baglan_kes(self):
        if self.okuyucu.acik:
            self.okuyucu.kapat(); self.baglanti_durumu(False); return
        port = self.c_port.currentText().strip()
        if not port:
            return QMessageBox.warning(self, "Uyarı", "Bir port seçin ya da yazın (örn. COM3 veya socket://localhost:5555).")
        try:
            baud = int(self.c_baud.currentText())
            self.temizle(); self.inceleme = False
            self.okuyucu.ac(port, baud, int(self.c_bit.currentText()), self.c_parite.currentText(), int(self.c_stop.currentText()))
        except Exception as e:
            return QMessageBox.warning(self, "Bağlanılamadı", f"{port} açılamadı:\n{e}")
        self.baglanti_durumu(True)

    def baglanti_durumu(self, bagli):
        self.b_baglan.setText("Bağlantıyı kes" if bagli else "Bağlan")
        self.b_baglan.setObjectName("tehlike" if bagli else "birincil")
        self.b_baglan.setStyle(self.b_baglan.style())
        self.l_durum.setText(f"Bağlı: {self.c_port.currentText()} @ {self.c_baud.currentText()}" if bagli else "Bağlı değil")
        for w in (self.c_port, self.c_baud, self.c_bit, self.c_parite, self.c_stop):
            w.setEnabled(not bagli)

    def hata_geldi(self, mesaj):
        self.okuyucu.kapat(); self.baglanti_durumu(False)
        self.statusBar().showMessage(mesaj, 8000)
        QMessageBox.warning(self, "Bağlantı koptu", mesaj)

    # ------------------------------------------------------------------ veri
    def ham_geldi(self, b):
        pass                                                   # ham akış satırlarla birlikte gösteriliyor

    def satir_geldi(self, satir, zaman):
        self.ham_metin.appendPlainText(satir)
        ciftler = satir_ayristir(satir, AYIRICILAR[self.c_ayirici.currentText()])
        if not ciftler:
            self.gecersiz += 1
            return
        if self.duraklat:
            return
        self.tampon.ekle(zaman, ciftler)
        if self.kaydedici.aktif:
            d = [self.tampon.kanallar[k][-1] for k in range(len(self.tampon.kanallar))]
            self.kaydedici.ekle(zaman, d)

    def gonder(self):
        metin = self.e_gonder.text()
        if not metin or not self.okuyucu.acik:
            return
        try:
            self.okuyucu.yaz(metin.encode() + SATIR_SONU[self.c_sonu.currentText()])
            self.ham_metin.appendPlainText(f">> {metin}")
        except Exception as e:
            QMessageBox.warning(self, "Gönderilemedi", str(e))

    def temizle(self):
        self.tampon.temizle(); self.t0 = None; self.gecersiz = 0
        self.ham_metin.clear()
        for e in self.egriler:
            self.grafik.removeItem(e)
        self.egriler = []; self.legend.clear(); self.tablo.setRowCount(0)

    def duraklat_degistir(self):
        self.duraklat = not self.duraklat
        self.b_duraklat.setText("Devam" if self.duraklat else "Durdur")

    # ----------------------------------------------------------------- çizim
    def _egri_hazirla(self):
        while len(self.egriler) < len(self.tampon.adlar):
            k = len(self.egriler)
            e = self.grafik.plot(pen=pg.mkPen(RENKLER[k % len(RENKLER)], width=2), name=self.tampon.adlar[k])
            self.egriler.append(e)
            self.tablo.blockSignals(True)
            self.tablo.insertRow(k)
            c = QTableWidgetItem(); c.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled); c.setCheckState(Qt.Checked)
            self.tablo.setItem(k, 0, c)
            ad = QTableWidgetItem(self.tampon.adlar[k]); ad.setForeground(QColor(RENKLER[k % len(RENKLER)]))
            f = ad.font(); f.setBold(True); ad.setFont(f); self.tablo.setItem(k, 1, ad)
            for j in range(2, 6):
                self.tablo.setItem(k, j, QTableWidgetItem("—"))
            self.tablo.blockSignals(False)

    def gorunurluk_uygula(self):
        for k, e in enumerate(self.egriler):
            e.setVisible(self.tablo.item(k, 0) is not None and self.tablo.item(k, 0).checkState() == Qt.Checked)

    def cizimi_yenile(self):
        if not len(self.tampon.t):
            return
        self._egri_hazirla()
        z = self.tampon.zaman()
        if self.t0 is None:
            self.t0 = z[0]
        x = z - self.t0
        for k, e in enumerate(self.egriler):
            e.setData(x, self.tampon.dizi(k), connect="finite")
        if not self.inceleme:
            son = x[-1]; pen = self.s_pencere.value()
            self.grafik.setXRange(max(0, son - pen), max(son, pen), padding=0)
        if self.k_oto.isChecked():
            self.grafik.enableAutoRange(axis="y")
        for k in range(len(self.egriler)):
            ist = self.tampon.istatistik(k)
            for j, v in zip(range(2, 6), (ist[4], ist[1], ist[2], ist[3])):
                it = self.tablo.item(k, j)
                if it:
                    it.setText(bicim(v))
        self.l_hiz.setText(f"Örnekleme: {self.tampon.ornekleme_hizi():.1f} Hz")
        self.l_say.setText(f"Satır: {self.tampon.toplam}   ·   anlaşılamayan: {self.gecersiz}")
        self.l_kayit.setText(f"● Kayıt: {self.kaydedici.adet} satır" if self.kaydedici.aktif else "")

    def imlec_hareketi(self, poz):
        if not self.grafik.sceneBoundingRect().contains(poz) or not self.egriler:
            self.cizgi_v.hide(); self.l_imlec.setText(""); return
        x = self.grafik.getPlotItem().vb.mapSceneToView(poz).x()
        self.cizgi_v.setPos(x); self.cizgi_v.show()
        z = self.tampon.zaman()
        if not len(z):
            return
        i = int(np.clip(np.searchsorted(z - (self.t0 or 0), x), 0, len(z) - 1))
        degerler = "  ".join(f"{self.tampon.adlar[k]}={bicim(float(self.tampon.kanallar[k][i]))}" for k in range(len(self.egriler)))
        self.l_imlec.setText(f"t={x:.2f} s   {degerler}")

    # ------------------------------------------------------- kayıt ve dosyalar
    def kayit_degistir(self):
        if self.kaydedici.aktif:
            self.kaydedici.durdur()
            self.a_kayit.setText("Kaydı başlat…")
            QMessageBox.information(self, "Kayıt bitti", f"{self.kaydedici.adet} satır yazıldı:\n{self.kaydedici.yol}")
            return
        yol, _ = QFileDialog.getSaveFileName(self, "Kayıt dosyası", f"kayit_{datetime.now():%Y%m%d_%H%M%S}.csv", "CSV (*.csv)")
        if yol:
            self.kaydedici.baslat(yol, self.tampon.adlar)
            self.a_kayit.setText("Kaydı durdur")

    def csv_ac(self):
        yol, _ = QFileDialog.getOpenFileName(self, "CSV aç", "", "CSV (*.csv)")
        if not yol:
            return
        try:
            adlar, t, veri = kayit.csv_oku(yol)
        except Exception as e:
            return QMessageBox.warning(self, "Açılamadı", f"Dosya okunamadı:\n{e}")
        if self.okuyucu.acik:
            self.okuyucu.kapat(); self.baglanti_durumu(False)
        self.temizle(); self.inceleme = True
        for i, ti in enumerate(t):
            self.tampon.ekle(ti, [(adlar[k], veri[k][i]) for k in range(len(adlar)) if veri[k][i] == veri[k][i]])
        self.cizimi_yenile()
        self.grafik.enableAutoRange()
        self.statusBar().showMessage(f"{yol} açıldı ({len(t)} satır)", 6000)

    def excel_aktar(self):
        if not len(self.tampon.t):
            return QMessageBox.information(self, "Veri yok", "Aktarılacak veri yok.")
        yol, _ = QFileDialog.getSaveFileName(self, "Excel'e aktar", f"veri_{datetime.now():%Y%m%d_%H%M%S}.xlsx", "Excel (*.xlsx)")
        if yol:
            z = self.tampon.zaman() - self.tampon.zaman()[0]
            try:
                kayit.excel_yaz(yol, self.tampon.adlar, list(z), [list(self.tampon.dizi(k)) for k in range(len(self.tampon.adlar))])
            except OSError as e:
                return QMessageBox.warning(self, "Yazılamadı", str(e))
            QMessageBox.information(self, "Tamam", f"Kaydedildi:\n{yol}")

    def closeEvent(self, e):
        self.okuyucu.kapat(); self.kaydedici.durdur()
        super().closeEvent(e)
