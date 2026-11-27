// Autentisering. Enkel delad nyckel i en header - rimligt när den enda
// som anropar API:t är din egen frontend, och betydligt mindre att hålla
// reda på än sessioner.
//
// Nyckeln jämförs tecken för tecken i konstant tid. En vanlig
// jämförelse avbryter vid första felaktiga tecknet, och skillnaden i
// svarstid går i teorin att mäta för att gissa sig fram.

import { timingSafeEqual } from "node:crypto";
import { API_KEY } from "./config.js";

function equal(a, b) {
  const bufA = Buffer.from(a);
  const bufB = Buffer.from(b);
  if (bufA.length !== bufB.length) return false;
  return timingSafeEqual(bufA, bufB);
}

export function requireApiKey(req, res, next) {
  // Tom nyckel betyder oppet API. Servern varnar om det vid start.
  if (!API_KEY) return next();

  const given = req.get("x-api-key") ?? "";
  if (!given || !equal(given, API_KEY)) {
    return res.status(401).json({ error: "Ogiltig eller saknad API-nyckel" });
  }
  next();
}
