#!/usr/bin/env python3
"""
golf - visa tolkade resultat från Wii-golftrackern.

Användning:
    ./golf              visa senaste rapporten
    ./golf golf         visa bara golfraderna ur senaste rapporten
    ./golf lista        lista alla sparade rapporter
    ./golf <nummer>     visa en specifik rapport ur listan
    ./golf trend        visa golfens skill level över tid

Lägg den i /home/pi/wii-golf-tracker/ och gör den körbar:
    chmod +x golf.py
Lägg gärna till ett alias i ~/.bashrc så den går att köra var som helst:
    alias golf='/home/pi/wii-golf-tracker/golf.py'
"""

import sys
from pathlib import Path

REPORTS_DIR = Path("/home/pi/wii-golf-tracker/reports")
LATEST_REPORT = REPORTS_DIR / "latest.txt"


def reports() -> list:
    """Alla rapporter, äldst först."""
    if not REPORTS_DIR.exists():
        return []
    return sorted(REPORTS_DIR.glob("report_*.txt"))


def show(path: Path) -> None:
    if not path.exists():
        print(f"Hittar ingen rapport ({path}).")
        print("Har Wiin pushat någon data än?")
        return
    print(f"--- {path.name} ---\n")
    print(path.read_text(encoding="utf-8"))


def golf_lines(text: str) -> list:
    """Plockar ut raderna som handlar om golf ur en rapport."""
    out = []
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("Golf:") or s.startswith("Frisbee Golf:"):
            out.append(s)
    return out


def cmd_golf() -> None:
    if not LATEST_REPORT.exists():
        print("Ingen rapport än.")
        return
    lines = golf_lines(LATEST_REPORT.read_text(encoding="utf-8"))
    if not lines:
        print("Hittade inga golfrader i rapporten.")
        return
    for line in lines:
        print(line)


def cmd_lista() -> None:
    rs = reports()
    if not rs:
        print("Inga rapporter sparade än.")
        return
    for i, p in enumerate(rs, 1):
        # filnamnet är report_YYYYMMDD_HHMMSS.txt
        stamp = p.stem.replace("report_", "")
        date, _, time = stamp.partition("_")
        pretty = f"{date[:4]}-{date[4:6]}-{date[6:]} {time[:2]}:{time[2:4]}"
        print(f"  {i:3}  {pretty}")


def cmd_trend() -> None:
    """Visar hur golfens skill level rört sig mellan rapporterna."""
    rs = reports()
    if not rs:
        print("Inga rapporter sparade än.")
        return

    print("  Datum             Senaste skill level")
    for p in rs:
        text = p.read_text(encoding="utf-8")
        level = None
        # Under rubriken "Skill Level" finns en rad som börjar med Golf:
        # följd av en lista med varden, nyaste forst.
        in_skill = False
        for line in text.splitlines():
            if "Skill Level" in line:
                in_skill = True
                continue
            if in_skill and line.strip().startswith("Golf:"):
                parts = line.split(":", 1)[1].split()
                if parts:
                    level = parts[0]
                break

        stamp = p.stem.replace("report_", "")
        date, _, time = stamp.partition("_")
        pretty = f"{date[:4]}-{date[4:6]}-{date[6:]} {time[:2]}:{time[2:4]}"
        print(f"  {pretty}   {level if level else '-'}")


def main() -> int:
    arg = sys.argv[1] if len(sys.argv) > 1 else ""

    if arg == "":
        show(LATEST_REPORT)
    elif arg == "golf":
        cmd_golf()
    elif arg in ("lista", "list"):
        cmd_lista()
    elif arg == "trend":
        cmd_trend()
    elif arg.isdigit():
        rs = reports()
        i = int(arg)
        if 1 <= i <= len(rs):
            show(rs[i - 1])
        else:
            print(f"Finns bara {len(rs)} rapporter.")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
