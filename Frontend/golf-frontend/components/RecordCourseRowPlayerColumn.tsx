// components/Records.tsx

import type { Course } from "@/lib/api";

export default function RecordCourseRowPlayerColumn({
    courses,
    players,
}: {
    courses: Course[];
    players: string[];
}) {
    // Six of ten courses are untouched - showing them all leaves the table
    // mostly empty
    //const played = courses.filter((c) => c.played);

    return (
        <table className="wii-table">
            <thead>
                <tr>
                    <th>Course</th>
                    {players.map((player) => (
                        <th key={player}>{player}</th>
                    ))}
                </tr>
            </thead>
            <tbody>
                {courses.map((course) => (
                    <tr key={course.course}>
                        <td>{course.course}</td>
                        {players.map((player) => {
                            const result = course.results.find((r) => r.player === player);
                            // The API marks shared leads, so several cells can highlight
                            const isLeader = course.leaders.includes(player);

                            return (
                                <td
                                    key={player}
                                    className={isLeader ? "font-semibold text-sky-600" : ""}
                                >
                                    {formatScore(result?.score)}
                                </td>
                            );
                        })}
                    </tr>
                ))}
            </tbody>
        </table>
    );
}

// undefined means the player never played this course - not a score of zero
function formatScore(score?: number) {
    if (score === undefined) return <span className="text-slate-300">–</span>;
    return score > 0 ? `+${score}` : `${score}`;
}