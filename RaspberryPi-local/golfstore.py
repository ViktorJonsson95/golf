#!/usr/bin/env python3
"""
Lagring för Wii-golftrackern.

All data ligger i golf-history.json. Filen uppdateras inkrementellt: vid
varje ny sparfil läses den befintliga filen in, det nya läggs till, och
resultatet skrivs tillbaka. Tidigare byggdes den om från samtliga
sparfiler vid varje push, vilket blir långsammare för varje runda som
spelas - nu rörs två filer oavsett hur många som samlats.

Sparfilen minns bara de 25 senaste händelserna, och samma poster kommer
med i varje hämtning. Ihopslagningen bygger därför på nycklar: en händelse
som redan finns läggs inte till igen, och historiken växer bortom vad
konsolen själv minns.

    python3 golfstore.py                    visa nulaget
    python3 golfstore.py las <fil.dat>      las in en sparfil
    python3 golfstore.py bygg-om            bygg om fran alla sparfiler
"""

import json
import os
import sys
import tempfile
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).parent
SAVES_DIR = BASE_DIR / "saves" / "history"
REPORTS_DIR = BASE_DIR / "reports"
HISTORY_JSON = REPORTS_DIR / "golf-history.json"


# --- Filhantering -----------------------------------------------------------

def load() -> dict:
    """Läser historiken, eller ger ett tomt utgångsläge om den inte finns."""
    if HISTORY_JSON.exists():
        return json.loads(HISTORY_JSON.read_text(encoding="utf-8"))
    return {"snapshots": [], "current": {}, "record_progression": {},
            "skill_history": {}, "events": [], "modes": []}


def save(state: dict) -> None:
    """Skriver historiken atomärt.

    Vi skriver till en temporärfil och byter namn i stället för att skriva
    över direkt. os.replace är atomärt på filsystemsnivå, så en avbruten
    skrivning lämnar antingen den gamla eller den nya filen - aldrig en
    halvskriven. Det är den enda egenskapen SQLite gav gratis som faktiskt
    spelade roll här.
    """
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    state["generated"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    fd, tmp = tempfile.mkstemp(dir=REPORTS_DIR, suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())      # tvinga ut datan till disk fore bytet
        os.replace(tmp, HISTORY_JSON)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


# --- Ihopslagning -----------------------------------------------------------

def event_key(e: dict, seq: int) -> str:
    """Nyckel som identifierar en händelse entydigt.

    Sammansatt av allt som skiljer händelser åt, plus ett löpnummer för de
    fall där två identiska händelser förekommer i samma hämtning - voldemo
    fick exempelvis två stämplar under samma minut.
    """
    n = "-" if e.get("new_score") is None else str(e["new_score"])
    o = "-" if e.get("old_score") is None else str(e["old_score"])
    return f"{e['timestamp']}|{e['kind']}|{e['player']}|{e['activity']}|{n}|{o}|{seq}"


def merge_skill(befintlig: list, ny: list) -> list:
    """Syr ihop två skill level-serier genom att matcha överlappet.

    Konsolen minns 25 värden per gren. Två hämtningar nära varandra delar
    en lång svans av identiska värden - vi letar upp det längsta överlappet
    och lägger bara till det som är nytt. Över tid blir serien längre än
    vad Wiin själv kan hålla.

    Båda listorna är i ordning äldst först.
    """
    if not befintlig:
        return list(ny)
    for n in range(min(len(befintlig), len(ny)), 0, -1):
        if befintlig[-n:] == ny[:n]:
            return befintlig + ny[n:]
    # Inget överlapp: hämtningarna ligger för långt isär, behåll båda
    return befintlig + list(ny)


def apply_snapshot(state: dict, parsed: dict, filnamn: str) -> dict:
    """Lägger in en tolkad sparfil i historiken.

    Samma funktion används för inkrementell uppdatering och för ombyggnad -
    en ombyggnad är bara ett tomt utgångsläge med varje sparfil applicerad
    i tur och ordning. Det garanterar att båda vägarna ger samma resultat.
    """
    if filnamn in state["snapshots"]:
        return state                       # redan inlast
    state["snapshots"].append(filnamn)

    # Nulaget ersatts helt - det ar en ogonblicksbild, inte nagot som
    # ackumuleras
    state["current"] = {
        "wii_records": parsed["wii_records"]["Golf"],
        "players": {
            namn: {
                "records": p["records"]["Golf"],
                "skill_level": p["skill_level"].get("Golf", []),
                "stamps": p["stamps"].get("Golf", []),
            }
            for namn, p in parsed["players"].items()
        },
    }
    state["modes"] = list(parsed["wii_records"]["Golf"].keys())

    # Rekordutveckling: bara nar ett varde faktiskt andrats
    for namn, p in parsed["players"].items():
        for lage, v in p["records"].get("Golf", {}).items():
            if v is None:
                continue
            kedja = state["record_progression"].setdefault(namn, {}).setdefault(lage, [])
            if not kedja or kedja[-1]["value"] != v:
                kedja.append({"value": v, "seen_in": filnamn})

    # Skill level: sparfilen ger nyast forst, vi lagrar aldst forst
    for namn, p in parsed["players"].items():
        s = p["skill_level"].get("Golf")
        if s:
            state["skill_history"][namn] = merge_skill(
                state["skill_history"].get(namn, []), list(reversed(s)))

    # Handelser: lagg till de som saknas
    kanda = {e["_key"] for e in state["events"] if "_key" in e}
    rakning = {}
    for e in parsed["recent_activity"]:
        grund = (e["timestamp"], e["kind"], e["player"], e["activity"],
                 e.get("new_score"), e.get("old_score"))
        seq = rakning.get(grund, 0)
        rakning[grund] = seq + 1
        nyckel = event_key(e, seq)
        if nyckel not in kanda:
            kanda.add(nyckel)
            state["events"].append({**e, "_key": nyckel})

    state["events"].sort(key=lambda e: e["timestamp"], reverse=True)
    return state


# --- Publika funktioner -----------------------------------------------------

def ingest(parsed: dict, filnamn: str) -> int:
    """Uppdaterar historiken med en ny sparfil. Returnerar antalet nya
    händelser."""
    state = load()
    fore = len(state["events"])
    apply_snapshot(state, parsed, filnamn)
    save(state)
    return len(state["events"]) - fore


def rebuild() -> dict:
    """Bygger om historiken från samtliga sparfiler.

    Behövs inte i det normala flödet, men råfilerna är den enda sanningen -
    går något fel i historiken går den alltid att återskapa.
    """
    sys.path.insert(0, str(BASE_DIR))
    from wsr_parse import Save

    state = {"snapshots": [], "current": {}, "record_progression": {},
             "skill_history": {}, "events": [], "modes": []}

    for f in sorted(SAVES_DIR.glob("*.dat")):
        try:
            apply_snapshot(state, Save(f.read_bytes()).parse(), f.name)
        except Exception as e:
            print(f"  hoppar over {f.name}: {e}", file=sys.stderr)

    save(state)
    return state


def summarise(state: dict) -> list:
    """Korta rader att skriva ut när ny data kommit in."""
    out = []

    nya = [e for e in state["events"] if e["kind"].endswith("Record")
           and e.get("new_score") is not None]
    if nya:
        out.append("Senaste rekord:")
        for e in nya[:3]:
            out.append(f"  {e['timestamp'][:16]}  {e['player']:<6} "
                       f"{e['activity']:<26} {e['old_score']:+d} -> {e['new_score']:+d}")

    senast = next((e for e in state["events"]
                   if e["kind"] == "Last Sport Played"), None)
    if senast:
        out.append(f"Senast spelat: {senast['player']} - {senast['activity']}"
                   f"  ({senast['timestamp'][:16]})")

    # Ledare per bana. Vid lika resultat delas ledningen, och lagena listas
    # i banordning - annars skiftar utskriften mellan hamtningar beroende
    # pa hur spelarblocken rakar ligga i filen.
    basta = {}
    for namn, p in state["current"].get("players", {}).items():
        for lage, v in p["records"].items():
            if v is None:
                continue
            if lage not in basta or v < basta[lage][0]:
                basta[lage] = (v, [namn])
            elif v == basta[lage][0]:
                basta[lage][1].append(namn)

    if basta:
        out.append("Ledare:")
        for lage in state.get("modes", []):
            if lage in basta:
                v, vilka = basta[lage]
                out.append(f"  {lage:<18} {v:+d}   {', '.join(sorted(vilka))}")

    return out


# --- Kommandorad ------------------------------------------------------------

def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""

    if arg == "las" and len(sys.argv) > 2:
        sys.path.insert(0, str(BASE_DIR))
        from wsr_parse import Save
        p = Path(sys.argv[2])
        nya = ingest(Save(p.read_bytes()).parse(), p.name)
        print(f"{nya} nya handelser fran {p.name}.")

    elif arg == "bygg-om":
        state = rebuild()
        langst = max((len(v) for v in state["skill_history"].values()), default=0)
        print(f"{len(state['snapshots'])} sparfiler, {len(state['events'])} "
              f"handelser, langsta skill-serie {langst} omgangar.")

    elif arg == "":
        state = load()
        if not state["snapshots"]:
            print("Ingen data an.")
            return 1
        for rad in summarise(state):
            print(rad)

    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
