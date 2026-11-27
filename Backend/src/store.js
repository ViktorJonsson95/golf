// Datalagret. Enda stället i koden som vet var datan kommer ifrån eller
// hur den ser ut. Rutterna frågar efter färdiga värden och rör aldrig
// filen.
//
// Python-sidan skriver ormfall (skill_level, new_score) eftersom det är
// konventionen där. Här översätts allt till kamelfall, så att API:t är
// konsekvent utåt oavsett hur filen ser ut.

import { readFile, stat } from "node:fs/promises";
import { DATA_FILE } from "./config.js";

let cache = null;
let cachedMtime = 0;

/**
 * Läser historikfilen. Resultatet cachas och läses bara om när filen
 * faktiskt ändrats - vi vet det på ändringstiden, eftersom Python-sidan
 * är den enda som skriver.
 */
async function read() {
  const { mtimeMs } = await stat(DATA_FILE);
  if (cache && mtimeMs === cachedMtime) return cache;

  cache = JSON.parse(await readFile(DATA_FILE, "utf8"));
  cachedMtime = mtimeMs;
  return cache;
}

/**
 * Banläge till identifierare: "Nine-hole Resort" blir "nine-hole-resort".
 * Används i /api/courses/{slug}, så den måste vara stabil - ändras den
 * slutar gamla länkar fungera.
 */
export function slugify(course) {
  return course.toLowerCase().replace(/\s+/g, "-");
}

// _key anvands bara for avdubbling pa Python-sidan och hor inte hemma
// i svaret. Poangfalten byter samtidigt till kamelfall.
function cleanEvent({ _key, new_score, old_score, ...rest }) {
  return {
    ...rest,
    ...(new_score !== undefined ? { newScore: new_score } : {}),
    ...(old_score !== undefined ? { oldScore: old_score } : {}),
  };
}

function playerSummary(name, p) {
  const skill = p.skill_level ?? [];
  return {
    name,
    records: p.records ?? {},
    skill: skill[0] ?? null,
    rounds: skill.length,
    stamps: p.stamps ?? [],
  };
}

// --- Spelare ----------------------------------------------------------

export async function getPlayers() {
  const data = await read();
  return Object.entries(data.current.players ?? {})
    .map(([name, p]) => playerSummary(name, p));
}

/**
 * En spelare med allt vi har.
 *
 * Namnet matchas skiftlägesokänsligt, så att /api/players/mackan
 * fungerar lika bra som /api/players/Mackan.
 */
export async function getPlayer(name) {
  const data = await read();
  const players = data.current.players ?? {};

  const key = Object.keys(players)
    .find((n) => n.toLowerCase() === name.toLowerCase());
  if (!key) return null;

  const p = players[key];
  const skill = p.skill_level ?? [];

  return {
    ...playerSummary(key, p),
    // Ur senaste sparfilen, nyast forst
    skillLevel: skill,
    // Hopsydd over alla hamtningar, aldst forst - langre an de 25
    // konsolen sjalv minns
    skillHistory: data.skill_history?.[key] ?? [],
    trend: skill.length > 1 ? skill[0] - skill[1] : 0,
    progression: data.record_progression?.[key] ?? {},
    // Spelet kapar namn till fem tecken i aktivitetsloggen
    events: (data.events ?? [])
      .filter((e) => e.player?.startsWith(key.slice(0, 5)))
      .map(cleanEvent),
  };
}

// --- Banor ------------------------------------------------------------

function courseEntry(data, course) {
  const players = data.current.players ?? {};

  const results = Object.entries(players)
    .map(([player, p]) => ({ player, score: p.records?.[course] }))
    .filter((r) => r.score !== null && r.score !== undefined)
    .sort((a, b) => a.score - b.score);

  // Lagre ar battre i golf, och flera spelare kan dela ledningen
  const best = results.length ? results[0].score : null;

  return {
    course,
    slug: slugify(course),
    wiiRecord: data.current.wii_records?.[course] ?? null,
    best,
    leaders: results.filter((r) => r.score === best).map((r) => r.player),
    results,
    played: results.length > 0,
  };
}

export async function getCourses() {
  const data = await read();
  return (data.modes ?? []).map((c) => courseEntry(data, c));
}

export async function getCourse(slug) {
  const data = await read();
  const course = (data.modes ?? []).find((c) => slugify(c) === slug.toLowerCase());
  return course ? courseEntry(data, course) : null;
}

// --- Rankning ---------------------------------------------------------

/**
 * Spelare sorterade på skill level, högst först.
 *
 * Ingen uppdelning på "tillräckligt många omgångar" - var den gränsen
 * går är en åsikt, och den hör hemma i gränssnittet. Här ligger bara
 * siffrorna och antalet omgångar, så att frontenden kan dra sin egen
 * linje.
 */
export async function getRanking() {
  const data = await read();

  return Object.entries(data.current.players ?? {})
    .map(([player, p]) => {
      const skill = p.skill_level ?? [];
      return {
        player,
        skill: skill[0] ?? null,
        rounds: skill.length,
        trend: skill.length > 1 ? skill[0] - skill[1] : 0,
        history: data.skill_history?.[player] ?? [...skill].reverse(),
      };
    })
    .filter((r) => r.skill !== null)
    .sort((a, b) => b.skill - a.skill);
}

// --- Händelser --------------------------------------------------------

/**
 * Händelser, nyast först. Listan växer bortom de 25 konsolen minns,
 * eftersom Python-sidan slår ihop varje hämtning med den befintliga.
 */
export async function getEvents({ limit = 50, kind = null, player = null } = {}) {
  const data = await read();
  let events = data.events ?? [];

  if (kind) {
    events = events.filter((e) => e.kind.toLowerCase() === kind.toLowerCase());
  }
  if (player) {
    const short = player.slice(0, 5).toLowerCase();
    events = events.filter((e) => e.player?.toLowerCase().startsWith(short));
  }

  return events.slice(0, limit).map(cleanEvent);
}

// --- Allt -------------------------------------------------------------

/**
 * Hela tillståndet i ett svar. Praktiskt under utveckling, och låter en
 * sida som behöver flera delar hämta dem på en gång i stället för att
 * göra sex anrop.
 */
export async function getSnapshot() {
  const data = await read();
  return {
    generated: data.generated ?? null,
    snapshots: data.snapshots?.length ?? 0,
    courses: await getCourses(),
    ranking: await getRanking(),
    players: await getPlayers(),
    events: (data.events ?? []).map(cleanEvent),
  };
}