import type { GolfEvent, Player } from "@/lib/api";

// "Last Sport Played" only says that someone played, with no result, so
// it is dropped here rather than in the API - other views may want it.
const HIDDEN_KINDS = ["Last Sport Played"];

export default function EventLog({
    events,
    players,
    limit = 15,
    className = "",
}: {
    events: GolfEvent[];
    players: Player[];
    limit?: number;
    className?: string;
}) {
    const shown = events
        .filter((e) => !HIDDEN_KINDS.includes(e.kind))
        .slice(0, limit);

    if (shown.length === 0) return <p>No events yet.</p>;

    return (
        <table className={`wii-table ${className}`}>
            <thead>
                <tr>
                    {/* One heading across all five columns */}
                    <th colSpan={5}>Latest events</th>
                </tr>
            </thead>
            <tbody>
                {shown.map((event, i) => (
                    <tr key={`${event.timestamp}-${i}`}>
                        <td>{event.timestamp.slice(0, 16)}</td>
                        <td>{fullName(event.player, players)}</td>
                        <td>{event.kind}</td>
                        <td>{stripGolf(event.activity)}</td>
                        <td>
                            {event.newScore !== undefined && event.oldScore !== undefined ? `${format(event.oldScore)} → ${format(event.newScore)}` : ""}
                        </td>
                    </tr>
                ))}
            </tbody>
        </table>
    );
}

// The game truncates names to five characters in the activity log, so
// "Mackan" is stored as "Macka". Match on prefix to get the full name
// back, and fall back to the truncated one if nobody matches.
function fullName(short: string, players: Player[]) {
    const match = players.find((p) => p.name.startsWith(short));

    if (match === undefined) {
        return short;
    }
    return match.name;
}

// Every activity is prefixed with the sport, which is always Golf here
function stripGolf(activity: string) {
    return activity.replace(/^Golf /, "");
}

function format(score: number) {
    return score > 0 ? `+${score}` : `${score}`;
}