#!/usr/bin/env python3
"""
Komplett parser för Wii Sports Resort-sparfiler.

Läser Sports2.dat direkt som bytes. Samma data som wii-inspect, men på
millisekunder i stället för minuter, eftersom vi slår upp byte på kända
positioner i stället för att konvertera hela filen till en 780 000 tecken
lång hexsträng och klippa delsträngar ur den med bash.

    python3 wsr_parse.py Sports2.dat            # läsbar utskrift
    python3 wsr_parse.py Sports2.dat --json     # JSON på stdout

Offsets kommer från wii-inspect (Aaron Feleke, GPL). Där räknar skripten i
hexadecimala TECKEN, vilket är dubbla byteoffset - deras doc()-funktion gör
just den omräkningen. Här räknar vi i byte rakt igenom.

Verifierat värde för värde mot wii-inspects utskrift för tio spelare.

FILFORMATET
  Magic            "WSP2"
  Spelarblock      0x82C0, upprepas var 0xDF4 byte
  Namn             UTF-16BE, nollterminerat
  Poängposter      fyra byte; signed 16-bit BE i de två första
  Spelad-flagga    höga nibbeln i byten två steg före posten; noll = ospelat
  Skill level      tre byte per post, 12-bitarsvärde delat i två fält
  Datum            12 bitar år, 4 månad (0-11), 5 dag, 5 timme, 6 minut
"""

import json
import struct
import sys
from pathlib import Path

MAGIC = b"WSP2"
PLAYER_BASE = 0x82C0
PLAYER_STEP = 0xDF4
MAX_PLAYERS = 12

# --- Offsets inuti ett spelarblock (absoluta for spelare 0) ----------------

P_POWER_CRUISING = 0x8A6E   # 6 varden, tiondelar
P_ARCHERY        = 0x8A96   # 3
P_FRISBEE_DOG    = 0x8ABE   # 1
P_3POINT         = 0x8AE6   # 1, tiondelar
P_BOWLING        = (0x8B0E, 0x8B36, 0x8B5E)
P_CANOEING       = 0x8B86   # 3 + 3 (target distance), hundradelar
P_RETURN_TT      = 0x8BAE
P_WAKEBOARDING   = 0x8BD6   # 3
P_GOLF           = 0x8C26   # 10
P_FRISBEE_GOLF   = 0x8C4E   # 10
P_SKYDIVING      = 0x8C9E
P_FLYOVER_5MIN   = (0x8BFE, 0x8C02)
P_SKILL_GOLF     = 0x88CD   # GOLF-raden; ovriga grenar ligger +/- 75 byte
P_STAMPS         = {        # 5 platser a 4 byte per gren
    "Swordplay Showdown": 0x8CEC, "Swordplay Duel": 0x8D00,
    "Speed Slice": 0x8D14, "Power Cruising": 0x8D28, "Archery": 0x8D50,
    "Frisbee Dog": 0x8D64, "3 Point Contest": 0x8D78,
    "Pickup Basketball": 0x8D8C, "Standard Bowling": 0x8D9C,
    "100 Pin Bowling": 0x8DB4, "Spin Control": 0x8DC8, "Canoeing": 0x8DF0,
    "Return Table Tennis": 0x8E04, "Table Tennis Match": 0x8E18,
    "Wakeboarding": 0x8E2C, "Island Flyover": 0x8E40, "Golf": 0x8E68,
    "Frisbee Golf": 0x8E7C, "Cycling": 0x8EA4, "Skydiving": 0x8EB8,
}

# Ordningen pa skill level-raderna. Golf ar referenspunkten.
SKILL_GAMES = ["Showdown", "Swordplay Duel", "Speed Slice", "Power Cruising",
               "Archery", "Frisbee Dog", "3 Point Contest",
               "Pickup Basketball", "Standard Bowling", "100 Pin Bowling",
               "Spin Control", "Canoeing", "Return Table Tennis",
               "Table Tennis Match", "Wakeboarding", "Golf", "Frisbee Golf",
               "Cycling", "Skydiving"]
SKILL_GOLF_INDEX = SKILL_GAMES.index("Golf")
SKILL_ROW_BYTES = 75        # 25 poster a 3 byte

# --- Wii-overgripande rekord (absoluta byteoffset) --------------------------

W_POWER_CRUISING = 3286
W_ARCHERY        = 4318
W_FRISBEE_DOG    = 5350
W_3POINT         = 6382
W_BOWLING        = (7414, 8446, 9478)
W_CANOEING       = (10510, 10514, 10516)
W_RETURN_TT      = 11542
W_WAKEBOARDING   = (12574, 12578, 12582)
W_GOLF           = 14638
W_FRISBEE_GOLF   = 15670
W_SKYDIVING      = 17734

# --- Aktivitetsloggen -------------------------------------------------------

ACTIVITY_OFFSETS = [0x4E34, 0x4FFC, 0x51C4, 0x538C, 0x5554, 0x571C, 0x58E4,
                    0x5AAC, 0x5C74, 0x5E3C, 0x6004, 0x61CC, 0x6394, 0x655C,
                    0x6724, 0x68EC, 0x6AB4, 0x6C7C, 0x6E44, 0x700C, 0x71D4,
                    0x739C, 0x7564, 0x772C, 0x78F4]

# Fyra-teckens-taggen atta byte fore datumet sager vad handelsen ar
EVENT_TAGS = {b"UpSc": "Record", b"GUni": "Stamp",
              b"MdlE": "Class", b"Play": "Last Sport Played"}

# Tio byte 422 in i posten skiljer klasshandelserna at
CLASS_KINDS = {"00000000000300000001": "All Pro Class",
               "00000000000400000000": "Superstar Class",
               "00000000000400000001": "All Superstar Class"}

POWER_CRUISING_COURSES = ["Beach", "Lagoon", "Lighthouse", "Marina",
                          "Cavern", "Shoals"]

GOLF_MODES = ["Resort A", "Resort B", "Resort C", "Classic A", "Classic B",
              "Classic C", "Special", "Nine-hole Resort", "Nine-hole Classic",
              "18 holes"]

# Sportkoderna i aktivitetsloggen
SPORT_IDS = {0x00: "Swordplay", 0x01: "Power Cruising", 0x02: "Archery",
             0x03: "Frisbee Dog", 0x04: "Basketball", 0x05: "Bowling",
             0x06: "Canoeing", 0x07: "Table Tennis", 0x08: "Wakeboarding",
             0x09: "Island Flyover", 0x0A: "Golf", 0x0B: "Frisbee Golf",
             0x0C: "Cycling", 0x0D: "Air Sports"}


class Save:
    def __init__(self, data: bytes):
        if data[:4] != MAGIC:
            raise ValueError(f"Fel filsignatur: {data[:4]!r}")
        self.d = data

    # --- lasprimitiver ------------------------------------------------------

    def u16(self, o): return struct.unpack_from(">H", self.d, o)[0]
    def s16(self, o): return struct.unpack_from(">h", self.d, o)[0]
    def u32(self, o): return struct.unpack_from(">I", self.d, o)[0]

    def played(self, o):
        """Spelad-flaggan: hoga nibbeln i byten tva steg fore posten.
        Utan den gar ett spelat nollresultat inte att skilja fran ospelat."""
        return o >= 2 and (self.d[o - 2] >> 4) != 0

    def score(self, o, signed=True, scale=1):
        if not self.played(o):
            return None
        v = self.s16(o) if signed else self.u16(o)
        return v / scale if scale != 1 else v

    def scores(self, o, count, signed=True, scale=1, stride=4):
        return [self.score(o + i * stride, signed, scale) for i in range(count)]

    def date(self, o):
        raw = self.u32(o)
        if raw == 0:
            return None
        return (f"{(raw >> 20) & 0xFFF:04d}-{((raw >> 16) & 0xF) + 1:02d}-"
                f"{(raw >> 11) & 0x1F:02d} {(raw >> 6) & 0x1F:02d}:{raw & 0x3F:02d}")

    def name_utf16(self, o, maxlen=22):
        return (self.d[o:o + maxlen].decode("utf-16-be", errors="replace")
                .split("\x00")[0].strip())

    def name_short(self, o):
        """Namnen i rekordhallar- och aktivitetslistorna ar UTF-16BE men
        kapade till fem tecken av spelet."""
        chars = [self.d[o + 1 + i * 2] for i in range(5)]
        s = "".join(chr(c) for c in chars if c not in (0, 0x20)).strip()
        return s or None

    # --- delar av filen -----------------------------------------------------

    def wii_records(self):
        return {
            "Power Cruising": self.scores(W_POWER_CRUISING, 6, False, 10),
            "Archery": self.scores(W_ARCHERY, 3, False),
            "Frisbee Dog": self.scores(W_FRISBEE_DOG, 1, False),
            "3 Point Contest": self.scores(W_3POINT, 1, False, 10),
            "Bowling": [self.score(o, False) for o in W_BOWLING],
            "Canoeing": [self.score(o, False, 100) for o in W_CANOEING],
            "Return Table Tennis": self.scores(W_RETURN_TT, 1, False),
            "Wakeboarding": [self.score(o, False) for o in W_WAKEBOARDING],
            "Golf": dict(zip(GOLF_MODES, self.scores(W_GOLF, 10))),
            "Frisbee Golf": dict(zip(GOLF_MODES,
                                     self.scores(W_FRISBEE_GOLF, 10))),
            "Skydiving": self.scores(W_SKYDIVING, 1, False),
        }

    def skill(self, base):
        """25 varden per gren, nyast forst.

        Varje post ar tre byte, men vardet ar 12 bitar splittat over tva
        falt: laga nibbeln i tredje byten blir de hoga bitarna, forsta
        byten de laga. Darfor gar varden som 1717 inte att hitta med en
        rak sokning i filen.

        Nollor i svansen betyder att sa manga omgangar inte spelats, inte
        att resultatet var noll - de klipps bort.
        """
        out = {}
        for i, game in enumerate(SKILL_GAMES):
            row = base + (i - SKILL_GOLF_INDEX) * SKILL_ROW_BYTES
            vals = [((self.d[row + g * 3 + 2] & 0x0F) << 8) | self.d[row + g * 3]
                    for g in range(25)]
            while vals and vals[-1] == 0:
                vals.pop()
            if vals:
                out[game] = vals
        return out

    def player(self, idx):
        off = idx * PLAYER_STEP
        name = self.name_utf16(PLAYER_BASE + off)
        if not name:
            return None, None

        can = self.scores(P_CANOEING + off, 3, False, 100)
        target = self.scores(P_CANOEING + off + 12, 3, False, 100)

        return name, {
            "records": {
                "Power Cruising": self.scores(P_POWER_CRUISING + off, 6, False, 10),
                "Archery": self.scores(P_ARCHERY + off, 3, False),
                "Frisbee Dog": self.scores(P_FRISBEE_DOG + off, 1, False),
                "3 Point Contest": self.scores(P_3POINT + off, 1, False, 10),
                "Bowling": [self.score(o + off, False) for o in P_BOWLING],
                "Canoeing": can,
                "Canoeing Target Distance": target,
                "Return Table Tennis": self.scores(P_RETURN_TT + off, 1, False),
                "Wakeboarding": self.scores(P_WAKEBOARDING + off, 3, False),
                "Golf": dict(zip(GOLF_MODES, self.scores(P_GOLF + off, 10))),
                "Frisbee Golf": dict(zip(GOLF_MODES,
                                         self.scores(P_FRISBEE_GOLF + off, 10))),
                "Skydiving": self.scores(P_SKYDIVING + off, 1, False),
            },
            "island_flyover_5min": {
                "i_points": self.score(P_FLYOVER_5MIN[0] + off, False),
                "balloons": self.score(P_FLYOVER_5MIN[1] + off, False),
            },
            "skill_level": self.skill(P_SKILL_GOLF + off),
            "stamps": {g: [x for x in (self.date(o + off + i * 4)
                                       for i in range(5)) if x]
                       for g, o in P_STAMPS.items()
                       if any(self.date(o + off + i * 4) for i in range(5))},
        }

    def players(self):
        out = {}
        for i in range(MAX_PLAYERS):
            if PLAYER_BASE + i * PLAYER_STEP + PLAYER_STEP > len(self.d):
                break
            name, data = self.player(i)
            if not name:
                break
            out[name] = data
        return out

    def describe(self, sport, sub, variant):
        """Bygger aktivitetsnamnet. Vilket av de tva undertypsfalten som
        galler skiljer sig mellan grenarna - svardsspel och bordtennis
        anvander det forsta, bagskytte och golf det andra."""
        name = SPORT_IDS.get(sport, f"Sport {sport:#04x}")
        nivaer = ["Beginner", "Intermediate", "Expert"]

        if sport == 0x00:
            return {5: "Swordplay Duel", 6: "Speed Slice"}.get(
                sub, f"Swordplay Showdown Stage {variant + 1}")
        if sport == 0x01 and variant < len(POWER_CRUISING_COURSES):
            return f"Power Cruising - {POWER_CRUISING_COURSES[variant]}"
        if sport in (0x02, 0x06, 0x08) and variant < 3:
            return f"{name} - {nivaer[variant]}"
        if sport == 0x04:
            return "3 Point Contest" if sub == 2 else f"Basketball {variant}"
        if sport == 0x05:
            return {2: "Standard Bowling", 4: "Spin Control Bowling"}.get(
                sub, f"Bowling {variant}")
        if sport == 0x07:
            return {5: "Table Tennis Match", 6: "Return Table Tennis"}.get(sub, name)
        if sport == 0x0D:
            return "Skydiving" if sub == 1 else f"Air Sports {variant}"
        if sport in (0x0A, 0x0B) and variant < len(GOLF_MODES):
            return f"{name} {GOLF_MODES[variant]}"
        return name

    def activity(self):
        """De 25 senaste handelserna.

        Layouten runt varje datumfalt, i byte relativt datumet:
          -8   fyra teckens tagg: UpSc/GUni/MdlE/Play
          +6   sportkod
          +10  undertyp
          +14  variant, t.ex. vilken golfbana
          +22  spelarnamn, kapat till fem tecken
          +414 skiljer Wii-rekord fran personligt rekord
          +418 nytt varde, +422 gammalt
        """
        events = []
        for o in ACTIVITY_OFFSETS:
            when = self.date(o)
            if not when:
                continue

            tag = bytes(self.d[o - 8:o - 4])
            kind = EVENT_TAGS.get(tag, tag.hex())
            if kind == "Record":
                kind = "Wii Record" if self.u16(o + 414) == 0 else "Personal Record"
            elif kind == "Class":
                # Tio byte lite langre fram skiljer de fyra klasshandelserna at
                kind = CLASS_KINDS.get(self.d[o + 422:o + 432].hex(), "Pro Class")

            sport_id = self.u16(o + 6)
            sub = self.u16(o + 10)
            variant = self.u16(o + 14)
            activity = self.describe(sport_id, sub, variant)

            e = {"timestamp": when, "kind": kind,
                 "player": self.name_short(o + 22), "activity": activity}

            if kind.endswith("Record") and sport_id in (0x0A, 0x0B):
                e["new_score"] = self.s16(o + 418)
                e["old_score"] = self.s16(o + 422)
            elif kind.endswith("Record"):
                e["new_score"] = self.u32(o + 416)
                e["old_score"] = self.u32(o + 420)

            events.append(e)
        return events

    def parse(self):
        return {"wii_records": self.wii_records(),
                "players": self.players(),
                "recent_activity": self.activity()}


def show(d):
    players = list(d["players"])
    print(f"{len(players)} spelare\n")
    print("GOLF - lagre ar battre, x = ospelat\n")
    print(f"{'':<18}" + "".join(f"{n[:7]:>8}" for n in players) + f"{'WII':>8}")
    for mode in GOLF_MODES:
        row = f"{mode:<18}"
        for n in players:
            v = d["players"][n]["records"]["Golf"][mode]
            row += f"{('x' if v is None else f'{v:+d}'):>8}"
        w = d["wii_records"]["Golf"][mode]
        row += f"{('x' if w is None else f'{w:+d}'):>8}"
        print(row)

    print("\nSKILL LEVEL, golf - nyast forst\n")
    for n in players:
        s = d["players"][n]["skill_level"].get("Golf")
        if s:
            print(f"  {n:<9} {s[0]:>5}   ({len(s)} omgangar)  {s[1:6]}")

    print("\nSENASTE HANDELSER\n")
    for e in d["recent_activity"]:
        sc = ""
        if e.get("new_score") is not None:
            sc = f"   {e['old_score']:+d} -> {e['new_score']:+d}"
        print(f"  {e['timestamp']}  {(e['player'] or '?'):<6} "
              f"{e['kind']:<18} {e['activity']}{sc}")


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 1
    p = Path(args[0])
    if not p.exists():
        print(f"Hittar inte {p}")
        return 1

    d = Save(p.read_bytes()).parse()
    print(json.dumps(d, indent=2, ensure_ascii=False)) if "--json" in sys.argv else show(d)
    return 0


if __name__ == "__main__":
    sys.exit(main())
