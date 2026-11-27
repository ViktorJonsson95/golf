// Rutterna. Varje funktion gör en sak: plockar ut parametrar, frågar
// datalagret, och svarar. All logik ligger i store.js - en rutt som
// räknar ut något är ett tecken på att gränsen glidit.

import { Router } from "express";
import {
  getPlayers, getPlayer, getCourses, getCourse,
  getRanking, getEvents, getSnapshot,
} from "../store.js";

export const router = Router();

// Ett fel i en async-hanterare fangas inte av Express om vi inte skickar
// det vidare sjalva. Den har omslutningen gor det for varje rutt.
const wrap = (fn) => (req, res, next) => fn(req, res, next).catch(next);

router.get("/players", wrap(async (req, res) => {
  res.json(await getPlayers());
}));

router.get("/players/:name", wrap(async (req, res) => {
  const player = await getPlayer(req.params.name);
  // 404 nar resursen inte finns, inte ett tomt svar med 200
  if (!player) {
    return res.status(404).json({ error: `Ingen spelare som heter ${req.params.name}` });
  }
  res.json(player);
}));

router.get("/courses", wrap(async (req, res) => {
  res.json(await getCourses());
}));

router.get("/courses/:slug", wrap(async (req, res) => {
  const course = await getCourse(req.params.slug);
  if (!course) {
    return res.status(404).json({ error: `Ingen bana som heter ${req.params.slug}` });
  }
  res.json(course);
}));

router.get("/ranking", wrap(async (req, res) => {
  res.json(await getRanking());
}));

router.get("/events", wrap(async (req, res) => {
  const raw = Number(req.query.limit);
  // Ogiltig limit ar ett klientfel, inte nagot att tyst ignorera
  if (req.query.limit !== undefined && (!Number.isInteger(raw) || raw < 1)) {
    return res.status(400).json({ error: "limit maste vara ett positivt heltal" });
  }
  res.json(await getEvents({
    limit: Math.min(raw || 50, 500),
    kind: req.query.kind ?? null,
    player: req.query.player ?? null,
  }));
}));

router.get("/snapshot", wrap(async (req, res) => {
  res.json(await getSnapshot());
}));