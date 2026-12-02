#!/usr/bin/env python3
"""
Wii Sports Resort save file receiver
------------------------------------
Lyssnar på en port och tar emot sparfilen som Wii-appen pushar efter varje
golfrunda. Sparar en tidsstämplad kopia om innehållet ändrats, tolkar den
och slår ihop resultatet med den befintliga historiken.

Protokollet mellan Wiin och Pi:n (definierat av oss, båda sidor måste vara
överens):
    1. Wii skickar filstorleken som 4 byte, big-endian unsigned int
    2. Wii skickar därefter exakt så många byte som är filens innehåll
    3. Wii stänger anslutningen

Filer i samma mapp som den här:
    wsr_parse.py    läser sparfilen
    golfstore.py    slår ihop och skriver golf-history.json

Inga externa beroenden.
"""

import hashlib
import socket
import struct
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wsr_parse import Save          # noqa: E402
import golfstore                     # noqa: E402

# --- Konfiguration -----------------------------------------------------

LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = 5555          # måste matcha PI_PORT i wii_golf_pusher.c

BASE_DIR = Path(__file__).parent
HISTORY_DIR = BASE_DIR / "saves" / "history"
LATEST_SAVE = BASE_DIR / "saves" / "Sports2_latest.dat"

RECV_TIMEOUT = 10           # sekunder att vänta på data efter anslutning
MAX_SIZE = 10_000_000       # rimlighetsgräns, sparfilen är ~380 KB


def log(*args):
    print(f"[{datetime.now():%Y-%m-%d %H:%M:%S}]", *args, flush=True)


def recv_exact(conn, n):
    """Tar emot exakt n byte. TCP kan dela upp datan i flera paket, vilket
    är normalt och inte ett feltillstånd."""
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(min(8192, n - len(buf)))
        if not chunk:
            raise ConnectionError("Wiin stangde anslutningen i fortid")
        buf.extend(chunk)
    return bytes(buf)


def handle(conn, addr):
    conn.settimeout(RECV_TIMEOUT)
    log(f"Anslutning fran {addr[0]}")

    size = struct.unpack(">I", recv_exact(conn, 4))[0]
    if not 0 < size <= MAX_SIZE:
        log(f"Orimlig filstorlek ({size}), avbryter.")
        return
    data = recv_exact(conn, size)

    # Andrades nagot sedan sist? Annars behover vi varken spara eller tolka.
    ny = hashlib.sha256(data).hexdigest()
    gammal = (hashlib.sha256(LATEST_SAVE.read_bytes()).hexdigest()
              if LATEST_SAVE.exists() else None)
    if ny == gammal:
        log(f"Mottog {size} byte - ingen forandring sedan sist.")
        return

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filnamn = f"Sports2_{stamp}.dat"
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)

    # Rafilen sparas FORST. Gar tolkningen fel kan vi gora om den senare,
    # men en forlorad sparfil gar inte att fa tillbaka.
    (HISTORY_DIR / filnamn).write_bytes(data)
    LATEST_SAVE.write_bytes(data)
    log(f"Ny data! {size} byte sparade som {filnamn}")

    try:
        parsed = Save(data).parse()
    except Exception as e:
        log(f"Kunde inte tolka sparfilen: {e}")
        return

    try:
        nya = golfstore.ingest(parsed, filnamn)
        log(f"{nya} nya handelser i historiken.")
    except Exception as e:
        log(f"Kunde inte uppdatera historiken: {e}")
        return

    rader = golfstore.summarise(golfstore.load())
    if rader:
        print()
        print("  " + "=" * 62)
        for r in rader:
            print(f"  {r}")
        print("  " + "=" * 62)
        print(flush=True)


def main():
    log(f"Lyssnar pa {LISTEN_HOST}:{LISTEN_PORT}, vantar pa Wii...")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((LISTEN_HOST, LISTEN_PORT))
        server.listen(1)

        while True:
            conn, addr = server.accept()
            try:
                with conn:
                    handle(conn, addr)
            except (ConnectionError, socket.timeout, OSError) as e:
                log(f"Fel vid mottagning fran {addr[0]}: {e}")


if __name__ == "__main__":
    sys.exit(main())
