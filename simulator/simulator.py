"""Sahte seri cihaz: TCP üzerinden satır satır sinyal gönderir.

PortIz'de port olarak  socket://localhost:5555  yazarak bağlanın.
Örnek:  python simulator/simulator.py --biçim etiket --hz 50
"""
import argparse
import math
import random
import select
import socket
import sys
import time


def calistir(port=5555, hz=20.0, bicim="virgul", sure=None, kanal=3):
    srv = socket.socket(); srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(("127.0.0.1", port)); srv.listen(1)
    print(f"Sahte cihaz hazır: socket://localhost:{port}  ({hz:g} Hz, biçim={bicim})", flush=True)
    srv.settimeout(1.0)
    bitis = time.time() + sure if sure else None
    while bitis is None or time.time() < bitis:
        try:
            c, _ = srv.accept()
        except socket.timeout:
            continue
        print("Bağlantı alındı", flush=True)
        t0 = time.time(); n = 0
        try:
            while bitis is None or time.time() < bitis:
                t = time.time() - t0
                v = [math.sin(2 * math.pi * 0.5 * t) * 10 + random.gauss(0, 0.2),
                     math.sin(2 * math.pi * 1.3 * t + 1) * 5 + 20 + random.gauss(0, 0.1),
                     (t % 4) * 2.5 + random.gauss(0, 0.05)][:kanal]
                if bicim == "virgul":
                    s = ",".join(f"{x:.3f}" for x in v)
                elif bicim == "bosluk":
                    s = " ".join(f"{x:.3f}" for x in v)
                else:
                    s = " ".join(f"{ad}:{x:.3f}" for ad, x in zip(("sicaklik", "basinc", "testere"), v))
                c.sendall((s + "\r\n").encode())
                n += 1
                if select.select([c], [], [], 0)[0]:         # porta komut gelirse yankıla
                    gelen = c.recv(256)
                    if not gelen:
                        break
                    c.sendall(b"# alindi: " + gelen.strip() + b"\r\n")
                time.sleep(1 / hz)
        except (BrokenPipeError, ConnectionError, OSError):
            print("Bağlantı koptu", flush=True)
        finally:
            c.close()
    srv.close()


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    a = argparse.ArgumentParser()
    a.add_argument("--port", type=int, default=5555)
    a.add_argument("--hz", type=float, default=20)
    a.add_argument("--biçim", "--bicim", dest="bicim", choices=["virgul", "bosluk", "etiket"], default="virgul")
    a.add_argument("--kanal", type=int, default=3, choices=[1, 2, 3])
    a.add_argument("--sure", type=float)
    x = a.parse_args()
    calistir(x.port, x.hz, x.bicim, x.sure, x.kanal)
