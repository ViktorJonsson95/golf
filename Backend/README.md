# golf-api

Express-API som serverar golfdata från en Wii Sports Resort-sparfil.

Läser `golf-history.json`, som skrivs av Python-pipelinen på Raspberry
Pi:n. API:t skriver aldrig — Python äger datan, det här lagret läser den.

## Komma igång

    npm install
    cp .env.example .env

Hämta en kopia av datafilen till utvecklingsmiljön:

    mkdir -p data
    scp pi@wii-tracker.local:/home/pi/wii-golf-tracker/reports/golf-history.json data/

Starta:

    npm run dev

`--watch` är inbyggt i Node och startar om servern när en fil ändras.
Ingen nodemon behövs.

## Endpoints

| Väg | Beskrivning |
|---|---|
| `GET /api/health` | Öppen. Svarar även utan nyckel. |
| `GET /api/players` | Alla spelare: rekord per banläge, skill, stämplar. |
| `GET /api/players/:name` | En spelare, allt. Skiftlägesokänsligt. 404 om okänd. |
| `GET /api/courses` | Alla tio banlägen med resultat och ledare. |
| `GET /api/courses/:slug` | Ett banläge, t.ex. `nine-hole-resort`. 404 om okänt. |
| `GET /api/ranking` | Spelare sorterade på skill level, högst först. |
| `GET /api/events` | Händelser, nyast först. |
| `GET /api/snapshot` | Hela tillståndet i ett svar. |

Alla utom `/api/health` kräver `x-api-key`-headern om `API_KEY` är satt.

### Frågeparametrar

`/api/events` tar `limit`, `kind` och `player`:

    /api/events?limit=20
    /api/events?kind=personal%20record
    /api/events?player=mackan

`kind` är ett av `Personal Record`, `Wii Record`, `Stamp`, `Pro Class`,
`Last Sport Played`. Både `kind` och `player` matchas skiftlägesokänsligt,
och `player` på prefix eftersom spelet kapar namn till fem tecken i
aktivitetsloggen.

### Om rankningen

`/api/ranking` sorterar men delar inte upp. Var gränsen går för att
"räknas" - hur många omgångar som krävs innan skill level betyder något -
är en åsikt, och den hör hemma i gränssnittet. API:t levererar `skill`
och `rounds`, frontenden drar sin egen linje.

### Om fältnamn

Python-sidan skriver ormfall (`skill_level`, `new_score`) eftersom det är
konventionen där. Datalagret översätter till kamelfall, så att API:t är
konsekvent utåt oavsett hur filen ser ut.

## Struktur

    src/config.js       all konfiguration, läst ur miljövariabler
    src/store.js        datalagret - enda stället som rör filen
    src/auth.js         kontroll av API-nyckeln
    src/routes/         en rutt per resurs
    src/index.js        middleware, felhantering, start

Gränsen mellan `store.js` och `routes/` är avsiktlig: rutterna plockar ut
parametrar och svarar, datalagret räknar. En rutt som räknar ut något är
ett tecken på att gränsen glidit.

## Drift på Pi:n

    scp -r src package.json pi@wii-tracker.local:/home/pi/golf-api/
    ssh pi@wii-tracker.local
    cd ~/golf-api && npm install --omit=dev

Sätt `DATA_FILE` till den riktiga sökvägen i `.env`:

    DATA_FILE=/home/pi/wii-golf-tracker/reports/golf-history.json