#!/usr/bin/env python3
"""
Wii Sports Resort save file receiver
------------------------------------
Lyssnar på en port och tar emot sparfilen som Wii-appen pushar efter varje
golfrunda. Sparar en tidsstämplad kopia om innehållet ändrats, tolkar den
med wsr_parse, skriver resultatet som JSON och lagrar aktivitetsloggen i
databasen.

Protokollet mellan Wiin och Pi:n (definierat av oss, båda sidor måste vara
överens):
    1. Wii skickar filstorleken som 4 byte, big-endian unsigned int
    2. Wii skickar därefter exakt så många byte som är filens innehåll
    3. Wii stänger anslutningen

Filer i samma mapp som den här:
    wsr_parse.py   läser sparfilen
    golfdb.py      databas och frågeverktyg

Inga externa beroenden. wii-inspect behövs inte längre - tolkningen sker i
Python och tar millisekunder i stället för minuter, vilket är det som gör
att en Raspberry Pi 3 hinner med efter varje runda.
"""

import hashlib
import json
import socket
import struct
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from wsr_parse import Save          # noqa: E402
import golfdb                        # noqa: E402

# --- Konfiguration -----------------------------------------------------

LISTEN_HOST = "0.0.0.0"
LISTEN_PORT = 5555          # måste matcha PI_PORT i wii_golf_pusher.c

BASE_DIR = Path("/home/pi/wii-golf-tracker")
HISTORY_DIR = BASE_DIR / "saves" / "history"
LATEST_SAVE = BASE_DIR / "saves" / "Sports2_latest.dat"
REPORTS_DIR = BASE_DIR / "reports"
LATEST_JSON = REPORTS_DIR / "latest.json"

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

    # Andrades nagot sedan sist? Annars behover vi inte spara eller tolka om.
    ny = hashlib.sha256(data).hexdigest()
    gammal = (hashlib.sha256(LATEST_SAVE.read_bytes()).hexdigest()
              if LATEST_SAVE.exists() else None)
    if ny == gammal:
        log(f"Mottog {size} byte - ingen forandring sedan sist.")
        return

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)

    # Rafilen sparas FORST. Gar tolkningen fel kan vi alltid gora om den
    # senare, men en forlorad sparfil gar inte att fa tillbaka.
    (HISTORY_DIR / f"Sports2_{stamp}.dat").write_bytes(data)
    LATEST_SAVE.write_bytes(data)
    log(f"Ny data! {size} byte sparade som Sports2_{stamp}.dat")

    try:
        parsed = Save(data).parse()
    except Exception as e:
        log(f"Kunde inte tolka sparfilen: {e}")
        return

    text = json.dumps(parsed, indent=2, ensure_ascii=False)
    (REPORTS_DIR / f"report_{stamp}.json").write_text(text, encoding="utf-8")
    LATEST_JSON.write_text(text, encoding="utf-8")

    try:
        nya = golfdb.ingest_events(parsed["recent_activity"])
        if nya:
            log(f"{nya} nya handelser lagrade i databasen.")
    except Exception as e:
        # Databasen ar ett tillagg. Gar den fel ska varken mottagningen
        # eller JSON-rapporten paverkas.
        log(f"Kunde inte lagra i databasen: {e}")

    # Bygg om den samlade golfhistoriken ur alla sparfiler. Den ar harledd
    # data och gar alltid att skapa pa nytt, sa ett fel har ar ofarligt.
    try:
        h = golfdb.build_history()
        if h:
            golfdb.HISTORY_JSON.write_text(
                json.dumps(h, indent=2, ensure_ascii=False), encoding="utf-8")
    except Exception as e:
        log(f"Kunde inte bygga historiken: {e}")

    rader = golfdb.summarise(parsed)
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
            # Loopen fortsatter och vantar pa nasta anslutning.


if __name__ == "__main__":
    sys.exit(main())