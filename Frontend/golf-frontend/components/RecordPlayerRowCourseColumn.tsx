import type { Player } from "@/lib/api";

export default function RecordPlayerRowCourseColumn({
    players,
    courses,
    className = "",
}: {
    players: Player[];
    courses: string[];
    className?: string;
}) {
    //filter out courses that have never been played, so we don't show a column for them
    const played = courses.filter((course) =>
        players.some((player) => player.records[course] != null),
    );
    return (
        <table className={`wii-table ${className}`}>
            <thead>
                <tr>
                    <th>Player</th>
                    {played.map((course) => (
                        <th key={course}>{course}</th>
                    ))}
                </tr>
            </thead>
            <tbody>
                {players.map((player) => (
                    <tr key={player.name}>
                        <td>{player.name}</td>
                        {played.map((course) => (
                            <td key={course}>{formatScore(player.records[course])}</td>
                        ))}
                    </tr>
                ))}
            </tbody>
        </table>
    );
}

// null means the course has never been played - not a score of zero.
// undefined covers a course key missing entirely, which shouldn't happen
// but costs nothing to handle.
function formatScore(score: number | null | undefined) {
    if (score == null) return <span className="text-slate-300">–</span>;
    return score > 0 ? `+${score}` : `${score}`;
}