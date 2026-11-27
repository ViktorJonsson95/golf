import { notFound } from "next/navigation";
import EventLog from "@/components/EventLog";
import HoleGallery from "@/components/HoleGallery";
import WiiScroll from "@/components/WiiScroll";
import { getCourse, getEvents, getPlayer, getPlayers } from "@/lib/api";
import { getMii } from "@/lib/miis";

// The id in the link (from the courses page) to the course's slug in the
// API, and the hole images to show for it
const COURSES: Record<string, { slug: string; holes: string[] }> = {
    classicA: { slug: "classic-a", holes: holes("WS", 1, 3) },
    classicB: { slug: "classic-b", holes: holes("WS", 4, 6) },
    classicC: { slug: "classic-c", holes: holes("WS", 7, 9) },
    resortA: { slug: "resort-a", holes: holes("WSR", 1, 3) },
    resortB: { slug: "resort-b", holes: holes("WSR", 4, 6) },
    resortC: { slug: "resort-c", holes: holes("WSR", 7, 9) },
    classic9hole: { slug: "nine-hole-classic", holes: holes("WS", 1, 9) },
    resort9hole: { slug: "nine-hole-resort", holes: holes("WSR", 1, 9) },
    "18hole": { slug: "18-holes", holes: [...holes("WSR", 1, 9), ...holes("WS", 1, 9)] },
    special: { slug: "special", holes: holes("WSR_Golf_Special", 1, 3, "") },
};

export default async function Page({ params }: PageProps<"/courses/[id]">) {
    const { id } = await params;
    const entry = COURSES[id];
    if (!entry) notFound();

    const [course, events, players] = await Promise.all([
        getCourse(entry.slug),
        getEvents(500),
        getPlayers(),
    ]);

    // How each record was improved over time is only kept per player, so
    // fetch the players who have a result here
    const details = await Promise.all(course.results.map((r) => getPlayer(r.player)));
    const progression = details
        .map((p) => ({ player: p.name, steps: p.progression[course.course] ?? [] }))
        .filter((p) => p.steps.length > 0);

    const courseEvents = events.filter((e) => e.activity === `Golf ${course.course}`);
    const leader = course.leaders[0];
    const leaderMii = leader ? getMii(leader, 1) : undefined;

    return (
        <main className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto">
            <div className="h-4"></div>
            <div className="flex flex-col gap-4 md:flex-row">
                <div className="wii-panel flex flex-1 flex-col items-center justify-center gap-1 p-6">
                    <span className="text-[1.2rem] font-semibold text-[#0078d7]">Best</span>
                    <div className="flex w-full items-center justify-center gap-2">
                        {leader && (leaderMii ? (
                            <video src={leaderMii.video} className="h-32 w-32"
                                autoPlay muted loop playsInline />
                        ) : (
                            <img src={`/miis/${leader}_headshot.png`} alt="" className="h-32 w-20" />
                        ))}
                        <span className="text-[2rem] font-semibold">{formatScore(course.best)}</span>
                    </div>
                    <span>{course.leaders.join(", ")}</span>
                </div>
                <div className="wii-panel flex flex-2 flex-col items-center gap-3 p-6">
                    <h1 className="text-[1.6rem] font-semibold text-[#0078d7]">{course.course}</h1>
                    <HoleGallery holes={entry.holes} />
                </div>
            </div>

            <div className="flex flex-col gap-4 md:flex-row">
                <WiiScroll className="flex-1">
                    <table className="wii-table">
                        <thead>
                            <tr>
                                <th>#</th>
                                <th>Player</th>
                                <th>Record</th>
                            </tr>
                        </thead>
                        <tbody>
                            {course.results.map((r, i) => (
                                <tr key={r.player} className={course.leaders.includes(r.player) ? "font-semibold text-sky-600" : ""}>
                                    <td>{i + 1}</td>
                                    <td>{r.player}</td>
                                    <td>{formatScore(r.score)}</td>
                                </tr>
                            ))}
                            {course.results.length === 0 && (
                                <tr>
                                    <td colSpan={3}>Nobody has played this course yet.</td>
                                </tr>
                            )}
                        </tbody>
                    </table>
                </WiiScroll>

                <WiiScroll className="flex-1">
                    <table className="wii-table">
                        <thead>
                            <tr>
                                <th>Player</th>
                                <th>Record progression</th>
                            </tr>
                        </thead>
                        <tbody>
                            {progression.map((p) => (
                                <tr key={p.player}>
                                    <td>{p.player}</td>
                                    <td>
                                        {p.steps.map((s, i) => (
                                            <span key={s.seen_in}>
                                                {i > 0 && " → "}
                                                {formatScore(s.value)}{" "}
                                                <span className="text-slate-400">({snapshotDate(s.seen_in)})</span>
                                            </span>
                                        ))}
                                    </td>
                                </tr>
                            ))}
                            {progression.length === 0 && (
                                <tr>
                                    <td colSpan={2}>No records yet.</td>
                                </tr>
                            )}
                        </tbody>
                    </table>
                </WiiScroll>
            </div>

            {/* The panel hides its overflow, so without a height of its own and
                shrink-0 the page squeezes it down to a thin strip. It scrolls
                inside itself instead, like the event logs on the other pages. */}
            <WiiScroll className="h-96 shrink-0">
                <EventLog events={courseEvents} players={players} limit={50} />
            </WiiScroll>

        </main>
    );
}

// Image paths for a range of holes, e.g. holes("WS", 1, 3) for Classic A
function holes(prefix: string, from: number, to: number, golf = "_Golf") {
    const paths = [];
    for (let n = from; n <= to; n++) {
        paths.push(`/holes/${prefix}${golf}_hole_${n}_map.png`);
    }
    return paths;
}

// null means nobody has set a score - not a score of zero
function formatScore(score: number | null) {
    if (score === null) return "–";
    return score > 0 ? `+${score}` : `${score}`;
}

// "Sports2_20260922_134918.dat" to "2026-09-22 13:49"
function snapshotDate(file: string) {
    const m = file.match(/(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})/);
    if (!m) return file;
    return `${m[1]}-${m[2]}-${m[3]} ${m[4]}:${m[5]}`;
}
