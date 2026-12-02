# Wii Golf Tracker

Automatic scoreboard for Wii Sports Resort golf.

A homebrew app on a (softmodded) Wii reads the game's save file straight out of
NAND and pushes it over the network. A Python pipeline decodes the binary,
an Express API serves it, and a Next.js frontend shows the standings.

No part of this uses an official API — the save file format was reverse
engineered byte by byte, and that is most of what this project actually is.

![Screenshot](docs/screenshot.png)

---

## How it works

```
Wii                     golf pusher (C, libogc)
                        reads /title/00010000/525a5450/data/Sports2.dat
                          │  raw TCP, port 5555
                          ▼
Host                    receiver (Python)
                        saves the raw file, then decodes it
                          │
                          ▼
                        golf-history.json
                          │
                          ▼
                        Express API  ──►  Next.js frontend
```

The JSON file is the only thing the two halves share. Everything above it is
Python, everything below is JavaScript, and they never talk directly.

Python owns all writing; the API only ever reads. That removes the whole
question of concurrent access.

### The push protocol

Four bytes of file size, big-endian, then the file. Then close. That is the
whole thing — a real protocol would have been more work than the problem
deserved on a home network.

---

## The save file format

`Sports2.dat` is 390 688 bytes and starts with the magic `WSP2`. None of the
layout below is documented anywhere official; it was found by searching for
known values and cross-checking against
[wii-inspect](https://github.com/Aaron98990/wii-inspect), whose bash scripts
were the starting point.

| What | Where |
|---|---|
| Player blocks | `0x82C0`, repeating every `0xDF4` bytes, ten of them |
| Player name | UTF-16BE at the start of each block |
| Golf records | `0x966` into the block, ten modes, four bytes each |
| Score | signed 16-bit big-endian, first two bytes of an entry |
| Played flag | high nibble of the byte two steps before the score |
| Console records | same structure at `0x392E` |
| Skill level | `0x88CD` is the Golf row; other sports sit ±75 bytes away |
| Stamps | `0x8E68` for golf, five slots of four bytes |
| Activity log | 25 fixed offsets from `0x4E34`, 456 bytes apart |

Three things were not obvious:

**The block stride is `0xDF4`, not `0xDE4`.** The article this started from
had it wrong, which is a sixteen-byte error that quietly corrupts every player
after the first.

**Skill level is a 12-bit value split across two fields.** Each entry is three
bytes: the low nibble of the third byte becomes the high bits, the first byte
the low ones. That is why a value like `1717` cannot be found anywhere in the
file by searching for it.

**A score of zero is not the same as unplayed.** Both read as `0x0000`, and only
the played flag tells them apart. Shaggy has a genuine `+0` on Resort B.

### Dates

32 bits: 12 for the year, 4 for the month (stored 0–11), 5 for the day, 5 for
the hour, 6 for the minute.

### Course positions

The ten golf records are, in order:

```
0  Resort A      3  Classic A     6  Special
1  Resort B      4  Classic B     7  Nine-hole Resort
2  Resort C      5  Classic C     8  Nine-hole Classic
                                  9  18 holes
```

This mapping was confirmed by cross-referencing the activity log, which records
both the mode name and the score, against the record array — four independent
events, all consistent.

### Verification

The Python parser was checked field by field against wii-inspect's output:
ten players' records, 190 skill level rows and 200 stamp rows, with zero
discrepancies.

---

## Repository layout

```
Wii/wii-golf-pusher-dev/   the homebrew app (C, devkitPPC + libogc)
wii-golf-tracker/          the receiver and parser (Python, no dependencies)
Backend/                   the API (Express)
Frontend/golf-frontend/    the site (Next.js, App Router)
```

The Python side is three files with one job each: `wii_push_receiver.py` knows
about the network, `wsr_parse.py` knows about the file format, and
`golfstore.py` knows about storage. None of them knows about the others' job.

### Where the data goes

The receiver writes everything below its own directory, so the whole dataset
moves with the folder:

```
wii-golf-tracker/
├── saves/
│   ├── Sports2_latest.dat     the most recent push
│   ├── history/               one Sports2_YYYYMMDD_HHMMSS.dat per push
│   └── tomma/                 saves with no player blocks, kept out of the way
├── reports/
│   └── golf-history.json      the merged history the API reads
└── receiver.log
```

The raw `.dat` is saved before anything tries to decode it, so a parser bug
never costs you data. `golf-history.json` can be thrown away and rebuilt from
`saves/history/` at any time:

```
python3 golfstore.py bygg-om
```

Some saves contain no player blocks at all — the console writes them that way
and the reason is not understood. The parser reports zero players for those;
move them to `saves/tomma/` and rebuild.

---

## Running it

Four parts, started in this order. The receiver and the API need to be running
before the frontend is useful.

### 1. Receiver

```
cd wii-golf-tracker
python3 wii_push_receiver.py
```

Listens on port 5555. On macOS the firewall will ask whether Python may accept
incoming connections — say yes, or the port stays closed silently.

### 2. API

```
cd Backend
npm install
cp .env.example .env     # then edit DATA_FILE
npm run dev
```

`DATA_FILE` must be the absolute path to `wii-golf-tracker/reports/golf-history.json`.

Check it with `curl localhost:3001/api/health` — `"data": true` means it found
the file.

### 3. Frontend

```
cd Frontend/golf-frontend
npm install
cp .env.example .env.local
npm run dev
```

`API_URL` points at the API. Data is fetched in Server Components, so the
browser never talks to the API directly — which means no CORS to configure and
no API key in the client bundle.

### 4. Wii app

Set `PI_IP` in `wii_golf_pusher.c` to the host's address, then:

```
cd Wii/wii-golf-pusher-dev
export PATH="/opt/devkitpro/devkitPPC/bin:$PATH"
make clean && make
```

Copy `wii_golf_pusher.dol` to `apps/wii_golf_pusher/boot.dol` on the Wii's SD
card or USB drive. Run it from the Homebrew Channel, or set Priiloader to
autoboot it so a restart is all it takes.

---

## Adapting this to another Wii

Honest list of what would need to change.

**The title ID is PAL.** `SAVE_PATH` in `wii_golf_pusher.c` uses `525a5450`.
NTSC is `525a5445`.

**The host IP is hardcoded.** It has to be edited and the app rebuilt. A DHCP
reservation for the host saves a lot of annoyance.

**The offsets are verified against one console.** They held across 27 save files
from the same Wii, but a console with a different number of Miis may well lay
things out differently. If the parser reports zero players, that is the first
place to look.

**The Mii videos are mine.** `Frontend/golf-frontend/lib/miis.ts` maps player
names to video files in `public/miis/`. Different Miis mean different files.

**Priiloader has to be installed already.** That is softmodding, and outside
what this repo can do for you.

---

## Two libogc gotchas

Both cost an evening, so they are written down here.

**`net_connect` blocks forever** when the host is simply off — nothing answers,
so there is no error to return and the console hangs until RESET. The fix is a
non-blocking socket, polled with a timeout. `net_fcntl` does not work for this;
pass `SOCK_NONBLOCK` to `net_socket` instead, which is declared in
`sys/socket.h` rather than `network.h`.

**`net_write` cannot take large buffers.** Asking it to send all 390 KB at once
makes it answer `-EAGAIN` forever without accepting a single byte. The
[WiiBrew page for PyOGC](https://wiibrew.org/wiki/WiiPy) notes that 1024 works
while 8192 returns a socket error. The sender chunks at 1024.

---

## Acknowledgements

[wii-inspect](https://github.com/Aaron98990/wii-inspect) by Aaron Feleke — the
bash scripts that first made the save file readable, and the reference the
Python parser was validated against.

[FakeWiiUI](https://github.com/PutrayanaSheva/FakeWiiUI) — the CSS kit the
frontend's Wii styling is built on.
