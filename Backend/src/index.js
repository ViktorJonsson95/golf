// Serverns startpunkt. Sätter ihop middleware i rätt ordning, kopplar in
// rutterna och startar lyssnaren.
//
// Ordningen spelar roll: CORS måste ligga före rutterna för att
// webbläsarens förfrågningar ska släppas igenom, och felhanteraren måste
// ligga sist för att fånga det som kastas i dem.

import express from "express";
import cors from "cors";
import { readFile } from "node:fs/promises";

import { PORT, API_KEY, CORS_ORIGINS, DATA_FILE } from "./config.js";
import { requireApiKey } from "./auth.js";
import { router } from "./routes/index.js";

const app = express();

app.use(cors({
  origin: CORS_ORIGINS,
  // Behovs bara om frontenden nagon gang skickar cookies
  credentials: true,
}));

// Enkel loggning. Varje rad visar metod, vag, statuskod och hur lang tid
// svaret tog - tillrackligt for att se vad som hander utan ett bibliotek.
app.use((req, res, next) => {
  const start = Date.now();
  res.on("finish", () => {
    const ms = Date.now() - start;
    console.log(`${req.method} ${req.originalUrl} ${res.statusCode} ${ms}ms`);
  });
  next();
});

// Halsokontrollen ligger utanfor autentiseringen, sa att man kan se att
// tjansten lever utan att ha nyckeln.
app.get("/api/health", async (req, res) => {
  let dataOk = false;
  try {
    await readFile(DATA_FILE, "utf8");
    dataOk = true;
  } catch {
    dataOk = false;
  }
  res.json({ status: "ok", data: dataOk, protected: Boolean(API_KEY) });
});

app.use("/api", requireApiKey, router);

// Okand vag. Utan den svarar Express med HTML, vilket blir forvirrande
// for en klient som vantar sig JSON.
app.use((req, res) => {
  res.status(404).json({ error: `Ingen sadan vag: ${req.originalUrl}` });
});

// Felhanteraren. Fyra argument ar det som gor att Express kanner igen
// den som just en felhanterare - ta inte bort "next" aven om den inte
// anvands.
app.use((err, req, res, next) => {
  console.error(err);
  // Saknas datafilen ar det inte ett serverfel utan ett tillstand:
  // Python-sidan har inte skrivit nagot an.
  if (err.code === "ENOENT") {
    return res.status(503).json({
      error: "Ingen data an - har nagon pushat fran Wiin?",
    });
  }
  res.status(500).json({ error: "Nagot gick fel" });
});

app.listen(PORT, () => {
  console.log(`API kor pa http://localhost:${PORT}`);
  console.log(`Laser data fran ${DATA_FILE}`);
  console.log(`Tillater anrop fran ${CORS_ORIGINS.join(", ")}`);
  if (!API_KEY) {
    console.warn("VARNING: API_KEY ar tom - API:t ar oppet for alla.");
  }
});
