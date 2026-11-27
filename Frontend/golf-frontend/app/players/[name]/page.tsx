import { notFound } from "next/navigation";
import EventLog from "@/components/EventLog";
import SkillChart from "@/components/SkillChart";
import WiiScroll from "@/components/WiiScroll";
import { getCourses, getPlayer, getPlayers } from "@/lib/api";
import { getMii } from "@/lib/miis";

export default async function Page({ params }: PageProps<"/players/[name]">) {
    // "voldemo" is safe as is, but a name with a space arrives encoded
    const name = decodeURIComponent((await params).name);

    const [players, courses] = await Promise.all([getPlayers(), getCourses()]);
    if (!players.some((p) => p.name === name)) notFound();

    const player = await getPlayer(name);

    const mii = getMii(name, randomPlace());

    // Courses the player has a score on, in the API's course order
    const records = courses
        .filter((c) => player.records[c.course] != null)
        .map((c) => ({
            course: c.course,
            score: player.records[c.course]!,
            isLeader: c.leaders.includes(name),
        }));

    // Mobile first: on a phone the panels are stacked and the page scrolls,
    // each panel with its own height. From lg they sit two by two and fill
    // the screen, with no page scroll.
    return (
        <main className="flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto lg:overflow-hidden">
            <div className="h-4"></div>
            <div className="flex shrink-0 flex-col gap-4 lg:h-1/2 lg:min-h-0 lg:shrink lg:flex-row">
                {/* Top left: random Mii clip and name */}
                <div className="wii-panel flex h-72 min-w-0 shrink-0 flex-col items-center justify-center gap-2 p-4 lg:h-auto lg:flex-2">
                    {/* Players without clips get their headshot instead */}
                    {mii ? (
                        <video src={mii.video} className="min-h-0 w-full flex-1 object-contain"
                            autoPlay muted loop playsInline />
                    ) : (
                        <img src={`/miis/${name}_headshot.png`} alt="" className="min-h-0 w-full flex-1 object-contain" />
                    )}
                    <h1 className="text-[1.4rem] font-semibold lg:text-[1.6rem] text-[#0078d7]">{name}</h1>
                </div>

                {/* Top right: record per course */}
                <WiiScroll className="h-64 shrink-0 lg:h-auto lg:flex-3">
                    <table className="wii-table">
                        <thead>
                            <tr>
                                <th>Course</th>
                                <th>Record</th>
                            </tr>
                        </thead>
                        <tbody>
                            {records.map((r) => (
                                <tr key={r.course} className={r.isLeader ? "font-semibold text-sky-600" : ""}>
                                    <td>{r.course}</td>
                                    <td>{formatScore(r.score)}</td>
                                </tr>
                            ))}
                            {records.length === 0 && (
                                <tr>
                                    <td colSpan={2}>No records yet.</td>
                                </tr>
                            )}
                        </tbody>
                    </table>
                </WiiScroll>
            </div>

            <div className="flex shrink-0 flex-col gap-4 lg:h-1/2 lg:min-h-0 lg:shrink lg:flex-row">
                {/* Bottom left: skill level graph and latest change. The chart
                    fills its parent, so it needs a fixed height when stacked */}
                <div className="wii-panel h-80 min-w-0 shrink-0 p-2 sm:p-4 lg:h-auto lg:flex-3">
                    <SkillChart history={player.skillHistory} skill={player.skill} trend={player.trend} />
                </div>

                {/* Bottom right: scrolling event log. The API already filters
                    the events down to this player */}
                <WiiScroll className="h-96 shrink-0 lg:h-auto lg:flex-2">
                    <EventLog events={player.events} players={players} limit={50} />
                </WiiScroll>
            </div>

        </main>
    );
}

// A new clip (first, second or third place pose) on every visit. Kept out
// of the component so React's purity rule stays happy - the page renders
// once per request anyway, since the API calls skip the cache.
function randomPlace() {
    return 1 + Math.floor(Math.random() * 3);
}

function formatScore(score: number) {
    return score > 0 ? `+${score}` : `${score}`;
}
