// components/SkillTable.tsx

import type { RankingEntry } from "@/lib/api";

export default function SkillTable({ entries, className = "" }: { entries: RankingEntry[]; className?: string }) {
    return (
        <table className={`wii-table ${className}`}>
            <thead>
                <tr>
                    <th>#</th>
                    <th>Player</th>
                    <th>Skill</th>
                    <th>Trend</th>
                </tr>
            </thead>
            <tbody>
                {entries.map((entry, i) => (
                    <tr key={entry.player}>
                        <td>{i + 1}</td>
                        <td>{entry.player}</td>
                        <td>{entry.skill}</td>
                        <td>{formatTrend(entry.trend)}</td>
                    </tr>
                ))}
            </tbody>
        </table>
    );
}

// Skill level can move either way between rounds, so show the direction
function formatTrend(trend: number) {
    if (trend === 0) return <span className="text-slate-400">–</span>;

    return trend > 0 ? (
        <span className="text-green-600">▲ {trend}</span>
    ) : (
        <span className="text-red-600">▼ {Math.abs(trend)}</span>
    );
}