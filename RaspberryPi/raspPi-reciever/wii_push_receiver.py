#!/usr/bin/env python3
"""
Wii Sports Resort save file receiver - push-läge
---------------------------------------------------
Ersätter den tidigare pull-baserade watchdogen. Istället för att Pi:n
ansluter ut till Wiin, står den här och LYSSNAR på en port. Wiin (via
det egna push-programmet) ansluter in och skickar filen; det här
scriptet tar bara emot bytes och sparar dem.

Enkelt binärt protokoll (vi uppfinner det själva, båda sidor måste
vara överens):
    1. Wii skickar filstorleken som 4 byte, big-endian unsigned int
    2. Wii skickar därefter exakt så många byte som är filens innehåll
    3. Wii stänger anslutningen

Krav: endast standardbiblioteket (socket, hashlib) - inget att installera.
"""

import hashlib
import shutil
import socket
import struct
import sys
from datetime import datetime
from pathlib import Path

# --- Konfiguration -----------------------------------------------------

LISTEN_HOST = "0.0.0.0"   # lyssna på alla nätverksgränssnitt
LISTEN_PORT = 5555         # valfri port - måste matcha vad Wii-koden skickar till

DATA_DIR = Path("/home/pi/wii-golf-tracker/saves")
LATEST_FILE = DATA_DIR / "Sports2_latest.dat"
HISTORY_DIR = DATA_DIR / "history"

# Hur länge vi väntar på data efter att en anslutning kommit in, innan
# vi ger upp och stänger den (skydd mot att en trasig/halv anslutning
# hänger sig och blockerar allt annat).
RECV_TIMEOUT = 10


def file_hash(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def recv_exact(conn: socket.socket, n: int) -> bytes:
    """Tar emot exakt n byte, även om de kommer uppdelade i flera paket
    (vilket är helt normalt över TCP och inte ett feltillstånd)."""
    buf = bytearray()
    while len(buf) < n:
        chunk = conn.recv(min(4096, n - len(buf)))
        if not chunk:
            raise ConnectionError("Wii stängde anslutningen i förtid")
        buf.extend(chunk)
    return bytes(buf)


def handle_connection(conn: socket.socket, addr) -> None:
    conn.settimeout(RECV_TIMEOUT)
    print(f"[{datetime.now()}] Inkommande anslutning från {addr}")

    # Steg 1: läs filstorleken (4 byte, big-endian)
    size_bytes = recv_exact(conn, 4)
    file_size = struct.unpack(">I", size_bytes)[0]

    if file_size == 0 or file_size > 10_000_000:  # sanity check, max 10 MB
        print(f"[{datetime.now()}] Orimlig filstorlek ({file_size}), avbryter.")
        return

    # Steg 2: läs själva filinnehållet
    data = recv_exact(conn, file_size)

    # Spara till en temp-fil först, hasha, jämför mot senaste kända
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    HISTORY_DIR.mkdir(parents=True, exist_ok=True)
    tmp_path = DATA_DIR / "Sports2_download.tmp"
    tmp_path.write_bytes(data)

    new_hash = file_hash(tmp_path)
    old_hash = file_hash(LATEST_FILE) if LATEST_FILE.exists() else None

    if new_hash == old_hash:
        print(f"[{datetime.now()}] Mottaget, men ingen förändring sedan sist.")
        tmp_path.unlink()
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    history_path = HISTORY_DIR / f"Sports2_{timestamp}.dat"
    shutil.copy2(tmp_path, history_path)
    shutil.move(tmp_path, LATEST_FILE)

    print(f"[{datetime.now()}] Ny data mottagen! Sparad som {history_path} ({file_size} byte)")

    # TODO: här kan du lägga anrop till din parser (wii-inspect-logiken)
    # för att extrahera scores direkt och skriva till en databas, t.ex.:
    # parse_and_store(history_path)


def main() -> int:
    print(f"[{datetime.now()}] Lyssnar på {LISTEN_HOST}:{LISTEN_PORT}, väntar på Wii...")

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:
        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind((LISTEN_HOST, LISTEN_PORT))
        server.listen(1)

        while True:
            conn, addr = server.accept()
            try:
                with conn:
                    handle_connection(conn, addr)
            except (ConnectionError, socket.timeout, OSError) as e:
                print(f"[{datetime.now()}] Fel vid mottagning från {addr}: {e}")
            # Loopen fortsätter automatiskt och väntar på nästa anslutning -
            # ingen omstart behövs mellan varje gång Wiin pushar.


if __name__ == "__main__":
    sys.exit(main())
