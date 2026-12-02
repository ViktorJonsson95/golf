#!/usr/bin/env python3
"""
Databas och frågeverktyg för Wii-golftrackern.

Sparfilen minns bara de 25 senaste händelserna, och äldre rullar ut när nya
kommer in. Genom att lagra varje hämtning och slå ihop dem bygger vi upp en
historik som är längre än vad konsolen själv minns.

Samma 25 poster kommer med i varje hämtning, så dubbletter måste hanteras.

Kör:
    python3 golfdb.py                    senaste händelserna
    python3 golfdb.py rekord             rekordutveckling per spelare
    python3 golfdb.py topplista          bästa resultat per banläge
    python3 golfdb.py spelare Toni       allt om en spelare
    python3 golfdb.py skill              aktuell skill level
    python3 golfdb.py las <fil.dat>      läs in en sparfil manuellt
    python3 golfdb.py historik           bygg golf-history.json ur alla sparfiler
"""

import json
import sqlite3
import sys
from datetime import datetime
from pathlib import Path

BASE_DIR = Path("/home/pi/wii-golf-tracker")
DB_PATH = BASE_DIR / "golf.db"
LATEST_JSON = BASE_DIR / "reports" / "latest.json"
HISTORY_JSON = BASE_DIR / "reports" / "golf-history.json"


def connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS events (
            uid        TEXT PRIMARY KEY,  -- se make_uid()
            ts         TEXT NOT NULL,
            kind       TEXT NOT NULL,
            player     TEXT,
            activity   TEXT NOT NULL,
            new_score  INTEGER,
            old_score  INTEGER,
            seq        INTEGER NOT NULL   -- skiljer identiska poster at
        )
    """)
    conn.execute("CREATE INDEX IF NOT EXISTS idx_player ON events(player)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_ts ON events(ts)")
    conn.commit()
    return conn


def make_uid(e: dict, seq: int) -> str:
    """Nyckel som identifierar en händelse entydigt.

    En vanlig UNIQUE-regel över kolumnerna duger inte: SQLite behandlar NULL
    som olikt sig självt, så varje händelse utan poäng - och de flesta saknar
    poäng - skulle läsas in på nytt vid varje hämtning. Med en textnyckel där
    NULL blir "-" fungerar jämförelsen."""
    n = "-" if e.get("new_score") is None else str(e["new_score"])
    o = "-" if e.get("old_score") is None else str(e["old_score"])
    return f"{e['timestamp']}|{e['kind']}|{e['player']}|{e['activity']}|{n}|{o}|{seq}"


def ingest_events(events: list) -> int:
    """Lägger in händelser i databasen. Returnerar antalet NYA poster.

    Två identiska händelser kan förekomma i samma hämtning - två stämplar
    samma minut, till exempel - så de numreras med ett löpnummer. Numreringen
    är stabil mellan hämtningar eftersom listan alltid kommer i samma ordning.
    """
    conn = connect()
    seen, rows = {}, []

    for e in events:
        nyckel = (e["timestamp"], e["kind"], e["player"], e["activity"],
                  e.get("new_score"), e.get("old_score"))
        seq = seen.get(nyckel, 0)
        seen[nyckel] = seq + 1
        rows.append((make_uid(e, seq), e["timestamp"], e["kind"], e["player"],
                     e["activity"], e.get("new_score"), e.get("old_score"), seq))

    before = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.executemany(
        "INSERT OR IGNORE INTO events "
        "(uid, ts, kind, player, activity, new_score, old_score, seq) "
        "VALUES (?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    after = conn.execute("SELECT COUNT(*) FROM events").fetchone()[0]
    conn.close()
    return after - before


def summarise(data: dict) -> list:
    """Korta rader att skriva ut när ny data kommit in."""
    out = []
    events = data.get("recent_activity", [])

    nya = [e for e in events if e["kind"].endswith("Record")
           and e.get("new_score") is not None]
    if nya:
        out.append("Senaste rekord:")
        for e in nya[:4]:
            out.append(f"  {e['timestamp'][:16]}  {e['player']:<6} "
                       f"{e['activity']:<26} {e['old_score']:+d} -> {e['new_score']:+d}")

    senast = next((e for e in events if e["kind"] == "Last Sport Played"), None)
    if senast:
        out.append(f"Senast spelat: {senast['player']} - {senast['activity']}"
                   f"  ({senast['timestamp'][:16]})")

    # Vem leder var. Vid lika resultat delas ledningen, och lagena listas
    # alltid i banordning - annars skiftar utskriften mellan hamtningar
    # beroende pa hur spelarblocken rakar ligga i filen.
    modes, basta = [], {}
    for namn, p in data.get("players", {}).items():
        for lage, v in p["records"].get("Golf", {}).items():
            if lage not in modes:
                modes.append(lage)
            if v is None:
                continue
            if lage not in basta or v < basta[lage][0]:
                basta[lage] = (v, [namn])
            elif v == basta[lage][0]:
                basta[lage][1].append(namn)

    if basta:
        out.append("Ledare:")
        for lage in modes:
            if lage in basta:
                v, vilka = basta[lage]
                out.append(f"  {lage:<18} {v:+d}   {', '.join(sorted(vilka))}")

    return out


# --- Fragefunktioner --------------------------------------------------------

def q(sql, args=()):
    conn = connect()
    rows = conn.execute(sql, args).fetchall()
    conn.close()
    return rows


def visa_senaste(n=25):
    rows = q("SELECT ts, kind, player, activity, new_score, old_score "
             "FROM events ORDER BY ts DESC LIMIT ?", (n,))
    if not rows:
        print("Databasen är tom.")
        return
    for ts, kind, player, activity, new, old in rows:
        sc = f"   {old:+d} -> {new:+d}" if new is not None else ""
        print(f"{ts}  {(player or '?'):<6} {kind:<18} {activity}{sc}")


def visa_rekord():
    rows = q("SELECT player, activity, ts, new_score, old_score FROM events "
             "WHERE kind IN ('Personal Record','Wii Record') "
             "ORDER BY player, activity, ts")
    if not rows:
        print("Inga rekordhändelser inlästa än.")
        return
    cur = None
    for player, activity, ts, new, old in rows:
        if (player, activity) != cur:
            cur = (player, activity)
            print(f"\n{player} - {activity}")
        print(f"  {ts}   {old:+d} -> {new:+d}")


def visa_topplista():
    rows = q("SELECT activity, player, MIN(new_score) b, ts FROM events "
             "WHERE new_score IS NOT NULL GROUP BY activity, player "
             "ORDER BY activity, b")
    if not rows:
        print("Inga poäng inlästa än.")
        return
    cur, plats = None, 0
    for activity, player, best, ts in rows:
        if activity != cur:
            cur, plats = activity, 0
            print(f"\n{activity}")
        plats += 1
        print(f"  {plats}. {player:<6} {best:+d}   ({ts[:10]})")


def visa_spelare(namn):
    # Spelet kapar namn till fem tecken i aktivitetsloggen
    rows = q("SELECT ts, kind, activity, new_score, old_score FROM events "
             "WHERE player LIKE ? ORDER BY ts DESC", (namn[:5] + "%",))
    if not rows:
        print(f"Hittar inget för '{namn}'.")
        return
    for ts, kind, activity, new, old in rows:
        sc = f"   {old:+d} -> {new:+d}" if new is not None else ""
        print(f"{ts}  {kind:<18} {activity}{sc}")


def visa_skill():
    """Aktuell skill level ur den senaste ögonblicksbilden.
    Skill level-arrayen i sparfilen ÄR historiken, så den behöver ingen
    databas - vi läser den direkt ur senaste JSON-filen."""
    if not LATEST_JSON.exists():
        print("Ingen sparfil inläst än.")
        return
    data = json.loads(LATEST_JSON.read_text(encoding="utf-8"))
    rader = []
    for namn, p in data["players"].items():
        s = p["skill_level"].get("Golf")
        if s:
            trend = s[0] - s[1] if len(s) > 1 else 0
            rader.append((s[0], namn, len(s), trend))
    for lvl, namn, n, trend in sorted(rader, reverse=True):
        pil = "upp" if trend > 0 else "ner" if trend < 0 else "still"
        print(f"  {namn:<9} {lvl:>5}   {n:>2} omgangar   {pil} {abs(trend)}")


def las_fil(path):
    """Läser in en sparfil manuellt: lagrar händelserna och skriver
    latest.json, så att 'skill' och annat som läser ögonblicksbilden
    fungerar även innan första riktiga pushen."""
    sys.path.insert(0, str(Path(__file__).parent))
    from wsr_parse import Save

    data = Save(Path(path).read_bytes()).parse()
    nya = ingest_events(data["recent_activity"])

    LATEST_JSON.parent.mkdir(parents=True, exist_ok=True)
    LATEST_JSON.write_text(json.dumps(data, indent=2, ensure_ascii=False),
                           encoding="utf-8")

    print(f"{nya} nya handelser inlasta fran {Path(path).name}.")


# --- Historik ---------------------------------------------------------------

def _merge_skill(ackumulerad: list, ny: list) -> list:
    """Syr ihop två skill level-serier genom att matcha överlappet.

    Sparfilen rymmer bara de 25 senaste värdena per gren, och äldre faller
    ur när nya kommer till. Två ögonblicksbilder tagna nära varandra delar
    därför en lång svans av identiska värden - vi letar upp det längsta
    överlappet och lägger bara till det som faktiskt är nytt.

    Båda listorna är i ordning äldst först här.
    """
    if not ackumulerad:
        return list(ny)

    # Prova det längsta möjliga överlappet först och arbeta nedåt
    for n in range(min(len(ackumulerad), len(ny)), 0, -1):
        if ackumulerad[-n:] == ny[:n]:
            return ackumulerad + ny[n:]

    # Inget överlapp: filerna ligger för långt isär, lägg till allt
    return ackumulerad + list(ny)


def build_history(save_dir: Path = None) -> dict:
    """Slår ihop alla sparfiler i history/ till en samlad bild av golfen:
    nuläget, hur rekorden rört sig över tid, en förlängd skill level-serie
    och alla händelser som någonsin setts."""
    sys.path.insert(0, str(Path(__file__).parent))
    from wsr_parse import Save, GOLF_MODES

    save_dir = save_dir or (BASE_DIR / "saves" / "history")
    filer = sorted(save_dir.glob("*.dat"))
    if not filer:
        return {}

    ogonblick = []
    for f in filer:
        try:
            ogonblick.append((f.name, Save(f.read_bytes()).parse()))
        except Exception as e:
            print(f"  hoppar over {f.name}: {e}", file=sys.stderr)

    if not ogonblick:
        return {}

    senaste = ogonblick[-1][1]

    # Rekordens utveckling: bara tillfallen da ett varde faktiskt andrades
    utveckling = {}
    for filnamn, snap in ogonblick:
        for namn, p in snap["players"].items():
            for lage, v in p["records"].get("Golf", {}).items():
                if v is None:
                    continue
                kedja = utveckling.setdefault(namn, {}).setdefault(lage, [])
                if not kedja or kedja[-1]["value"] != v:
                    kedja.append({"value": v, "seen_in": filnamn})

    # Skill level, hopsydd over alla ogonblicksbilder
    skill = {}
    for _, snap in ogonblick:
        for namn, p in snap["players"].items():
            s = p["skill_level"].get("Golf")
            if not s:
                continue
            # Sparfilen ger nyast forst; vand till aldst forst infor hopsyning
            skill[namn] = _merge_skill(skill.get(namn, []), list(reversed(s)))

    # Handelser fran samtliga filer, avdubblade
    sedda, handelser = set(), []
    for _, snap in ogonblick:
        rakning = {}
        for e in snap["recent_activity"]:
            nyckel = make_uid(e, rakning.get(str(e), 0))
            rakning[str(e)] = rakning.get(str(e), 0) + 1
            if nyckel not in sedda:
                sedda.add(nyckel)
                handelser.append(e)
    handelser.sort(key=lambda e: e["timestamp"], reverse=True)

    return {
        "generated": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "snapshots": [f for f, _ in ogonblick],
        "current": {
            "wii_records": senaste["wii_records"]["Golf"],
            "players": {
                namn: {
                    "records": p["records"]["Golf"],
                    "skill_level": p["skill_level"].get("Golf", []),
                    "stamps": p["stamps"].get("Golf", []),
                }
                for namn, p in senaste["players"].items()
            },
        },
        "record_progression": utveckling,
        "skill_history": {n: v for n, v in skill.items() if v},
        "events": handelser,
        "modes": list(GOLF_MODES),
    }


def skriv_historik():
    h = build_history()
    if not h:
        print("Inga sparfiler i saves/history/ att bygga av.")
        return
    HISTORY_JSON.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_JSON.write_text(json.dumps(h, indent=2, ensure_ascii=False),
                            encoding="utf-8")
    langst = max((len(v) for v in h["skill_history"].values()), default=0)
    print(f"Skrev {HISTORY_JSON.name}: {len(h['snapshots'])} sparfiler, "
          f"{len(h['events'])} handelser, langsta skill-serie {langst} omgangar.")


def main():
    arg = sys.argv[1] if len(sys.argv) > 1 else ""
    if arg in ("", "senaste"):
        visa_senaste()
    elif arg == "rekord":
        visa_rekord()
    elif arg == "topplista":
        visa_topplista()
    elif arg == "skill":
        visa_skill()
    elif arg == "spelare" and len(sys.argv) > 2:
        visa_spelare(sys.argv[2])
    elif arg == "las" and len(sys.argv) > 2:
        las_fil(sys.argv[2])
    elif arg == "historik":
        skriv_historik()
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())