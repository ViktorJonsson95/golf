import "server-only";

// Calls against the Express API. Server-side only - the "server-only"
// import above makes the build fail if this file is ever imported from a
// client component, which would leak API_KEY into the browser bundle.

const API_URL = process.env.API_URL ?? "http://localhost:3001";
const API_KEY = process.env.API_KEY ?? "";

// --- Types -------------------------------------------------------------
// These describe the shape of the API responses. Typing the boundary is
// what keeps the rest of the app type-safe: without it every response is
// `any` and mistakes surface at runtime instead of while writing code.

/** Course name to score. null means the course has never been played. */
export type Records = Record<string, number | null>;

export type Player = {
    name: string;
    records: Records;
    skill: number | null;
    rounds: number;
    stamps: string[];
};

export type GolfEvent = {
    timestamp: string;
    kind: string;
    player: string;
    activity: string;
    newScore?: number;
    oldScore?: number;
};

/** A single player, with everything the API has about them. */
export type PlayerDetail = Player & {
    /** Newest first, from the most recent save file. */
    skillLevel: number[];
    /** Oldest first, stitched across every fetch - longer than the 25 the
     *  console itself remembers. */
    skillHistory: number[];
    trend: number;
    progression: Record<string, { value: number; seen_in: string }[]>;
    events: GolfEvent[];
};

export type Course = {
    course: string;
    slug: string;
    wiiRecord: number | null;
    best: number | null;
    /** More than one player can share the lead. */
    leaders: string[];
    results: { player: string; score: number }[];
    played: boolean;
};

export type RankingEntry = {
    player: string;
    skill: number;
    rounds: number;
    /** Difference against the previous round. */
    trend: number;
    history: number[];
};

export type Snapshot = {
    generated: string | null;
    snapshots: number;
    courses: Course[];
    ranking: RankingEntry[];
    players: Player[];
    events: GolfEvent[];
};

// --- Request helper ----------------------------------------------------

async function get<T>(path: string): Promise<T> {
    const res = await fetch(`${API_URL}${path}`, {
        headers: API_KEY ? { "x-api-key": API_KEY } : {},
        // Always fresh while developing. Switch to
        // next: { revalidate: 60 } once the page settles.
        cache: "no-store",
    });

    // fetch only throws on network failure, not on 404 or 500
    if (!res.ok) throw new Error(`${path} responded ${res.status}`);

    return res.json() as Promise<T>;
}

// --- Endpoints ---------------------------------------------------------

export const getSnapshot = () => get<Snapshot>("/api/snapshot");
export const getRanking = () => get<RankingEntry[]>("/api/ranking");
export const getCourses = () => get<Course[]>("/api/courses");
export const getPlayers = () => get<Player[]>("/api/players");

export const getPlayer = (name: string) =>
    get<PlayerDetail>(`/api/players/${encodeURIComponent(name)}`);

export const getCourse = (slug: string) =>
    get<Course>(`/api/courses/${encodeURIComponent(slug)}`);

export const getEvents = (limit = 50) =>
    get<GolfEvent[]>(`/api/events?limit=${limit}`);