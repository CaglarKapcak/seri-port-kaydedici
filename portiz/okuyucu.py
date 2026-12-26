"""Seri portu ayrı bir iş parçacığında okuyup satırları geri çağrıyla iletir."""
import threading
import time

import serial
import serial.tools.list_ports

PARITE = {"Yok": serial.PARITY_NONE, "Çift": serial.PARITY_EVEN, "Tek": serial.PARITY_ODD}
SATIR_SONU = {"Yok": b"", "\\n": b"\n", "\\r": b"\r", "\\r\\n": b"\r\n"}


def portlari_tara():
    """[(aygıt, açıklama), ...] döndürür."""
    return [(p.device, p.description) for p in sorted(serial.tools.list_ports.comports())]


class SeriOkuyucu:
    def __init__(self, satir_cb, hata_cb=None, ham_cb=None):
        self.satir_cb, self.hata_cb, self.ham_cb = satir_cb, hata_cb, ham_cb
        self._port = None
        self._is = None
        self._dur = threading.Event()
        self.kilit = threading.Lock()

    @property
    def acik(self):
        return self._port is not None and self._is is not None and self._is.is_alive()

    def ac(self, port, baud=115200, veri_bit=8, parite="Yok", stop=1):
        """port: 'COM3' ya da 'socket://host:port', 'loop://' gibi pyserial adresi."""
        self.kapat()
        self._port = serial.serial_for_url(port, baudrate=baud, bytesize=veri_bit, parity=PARITE[parite],
                                           stopbits=stop, timeout=0.1)
        self._dur.clear()
        self._is = threading.Thread(target=self._dongu, daemon=True)
        self._is.start()

    def kapat(self):
        self._dur.set()
        if self._is and self._is.is_alive() and self._is is not threading.current_thread():
            self._is.join(1.5)
        with self.kilit:
            if self._port:
                try:
                    self._port.close()
                except Exception:
                    pass
            self._port = None
        self._is = None

    def yaz(self, veri: bytes):
        with self.kilit:
            if not self._port:
                raise serial.SerialException("Port açık değil")
            self._port.write(veri)

    def _dongu(self):
        tampon = b""
        try:
            while not self._dur.is_set():
                parca = self._port.read(self._port.in_waiting or 1)
                if not parca:
                    continue
                if self.ham_cb:
                    self.ham_cb(parca)
                tampon += parca
                while True:
                    i = tampon.find(b"\n")
                    if i < 0:
                        break
                    satir, tampon = tampon[:i], tampon[i + 1:]
                    self.satir_cb(satir.decode("utf-8", errors="replace").rstrip("\r"), time.time())
                if len(tampon) > 65536:                     # satır sonu hiç gelmiyorsa belleği şişirme
                    tampon = tampon[-4096:]
        except Exception as e:                             # kablo çekildi, port kapandı vb.
            if not self._dur.is_set() and self.hata_cb:
                self.hata_cb(f"Port okunamadı: {e}")
