#!/usr/bin/env python3
r"""
Genererar animation.h fran frames.txt.

Poangen med det har steget ar escapningen: i C betyder ett ensamt bakstreck
borjan pa en escape-sekvens, sa "\o/" blir bara "o/" och "/\" blir trasigt.
Alla bakstreck maste skrivas som "\\" i kallkoden. Att gora det for hand gar
sonder varje gang man kopierar filen - darfor skriver vi konsten som vanlig
text i frames.txt och later det har skriptet oversatta.

Kor:  python3 gen_animation.py
"""

import sys
from pathlib import Path

SRC = Path(__file__).parent / "frames.txt"
DST = Path(__file__).parent / "animation.h"

WIDTH = 60      # alla rader fylls ut till den har bredden
POLE_COL = 54   # flaggstangen ska sta har i varje bildruta (0-indexerat)


def read_frames(path: Path) -> list:
    """Laser frames.txt och returnerar en lista av bildrutor.
    Varje bildruta ar en lista av textrader."""
    frames = []
    current = None

    for raw in path.read_text(encoding="utf-8").splitlines():
        if raw.startswith("#"):
            continue
        if raw.startswith("---"):
            if current is not None:
                frames.append(current)
            current = []
            continue
        if current is not None:
            current.append(raw.rstrip("\n"))

    if current:
        frames.append(current)
    return frames


def check(frames: list) -> list:
    """Varnar for vanliga misstag utan att avbryta: olika antal rader mellan
    bildrutor, rader som ar for langa, eller en flaggstang som flyttat pa sig."""
    warnings = []
    row_counts = {len(f) for f in frames}

    if len(row_counts) > 1:
        warnings.append(
            f"Bildrutorna har olika antal rader: {sorted(row_counts)}. "
            "Alla maste ha lika manga - kortare rutor fylls ut med tomma rader."
        )

    for i, frame in enumerate(frames, 1):
        for j, row in enumerate(frame):
            if len(row) > WIDTH:
                warnings.append(
                    f"Bildruta {i}, rad {j+1}: {len(row)} tecken (max {WIDTH}) - klipps av."
                )
        # Stangen bor sta still. Sista raden ar marken, den hoppar vi over.
        for j, row in enumerate(frame[:-1]):
            if len(row) > POLE_COL and row[POLE_COL] not in ("|", "o"):
                warnings.append(
                    f"Bildruta {i}, rad {j+1}: kolumn {POLE_COL+1} ar "
                    f"'{row[POLE_COL]}', inte flaggstangen."
                )
    return warnings


def to_c(frames: list) -> str:
    rows_per_frame = max(len(f) for f in frames)

    lines = [
        "// GENERERAD FIL - redigera inte har.",
        "// Andra i frames.txt och kor: python3 gen_animation.py",
        "//",
        "// ASCII-golfaren bygger pa ett motiv av Joan Stark (signaturen \"jgs\").",
        f"#define ANIM_FRAMES {len(frames)}",
        f"#define ANIM_ROWS {rows_per_frame}",
        "",
        "static const char *ANIMATION[ANIM_FRAMES][ANIM_ROWS] = {",
    ]

    for frame in frames:
        padded = frame + [""] * (rows_per_frame - len(frame))
        lines.append("    {")
        for row in padded:
            # Har sker escapningen: bakstreck forst (annars escapar vi vara
            # egna escape-tecken), sedan citattecken.
            safe = row[:WIDTH].replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'        "{safe}",')
        lines.append("    },")

    lines.append("};")
    return "\n".join(lines) + "\n"


def main() -> int:
    if not SRC.exists():
        print(f"Hittar inte {SRC.name}")
        return 1

    frames = read_frames(SRC)
    if not frames:
        print("Inga bildrutor hittades. Avskiljer du dem med --- ?")
        return 1

    for w in check(frames):
        print(f"  Varning: {w}")

    DST.write_text(to_c(frames), encoding="utf-8")
    print(f"Skrev {DST.name}: {len(frames)} bildrutor, "
          f"{max(len(f) for f in frames)} rader var.")
    return 0


if __name__ == "__main__":
    sys.exit(main())