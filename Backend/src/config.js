// All konfiguration läses här och ingen annanstans. Det gör att samma kod
// kan köras på Macen under utveckling och på Pi:n i drift - bara .env
// skiljer sig åt. Ingen sökväg eller port ska stå hårdkodad i resten av
// koden.


const env = process.env;

export const PORT = Number(env.PORT ?? 3001);

// Sökvägen till filen Python-sidan skriver.
export const DATA_FILE = env.DATA_FILE ?? "./data/golf-history.json";

// Tom nyckel betyder öppet API. Rimligt lokalt, inte annars - därför
// varnar servern vid start om den saknas.
export const API_KEY = env.API_KEY ?? "";

// Webbläsaren blockerar anrop till en annan domän än sidans egen om inte
// servern uttryckligen tillåter det. Under utveckling ligger frontenden
// på en annan port, vilket räknas som en annan domän.
export const CORS_ORIGINS = (env.CORS_ORIGINS ?? "http://localhost:3000")
  .split(",")
  .map((s) => s.trim())
  .filter(Boolean);

// Hur många omgångar som krävs för att räknas in i topplistan. Skill level
// börjar nära noll och klättrar, så den som spelat två gånger hamnar sist
// oavsett hur bra hen är - utan ett minimikrav straffas nybörjare.
export const MIN_ROUNDS = Number(env.MIN_ROUNDS ?? 5);
