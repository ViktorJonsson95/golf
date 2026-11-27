"use client";

// Skill level over time as a line. Recharts measures its container and
// handles hover in the browser, so this has to be a client component.

import { CartesianGrid, LabelList, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";

const LINE = "#0078d7";
const GRID = "#d6e9f8";
const MUTED = "#64748b";

export default function SkillChart({
    history,
    skill,
    trend,
}: {
    /** Oldest first */
    history: number[];
    skill: number | null;
    trend: number;
}) {
    const data = history.map((value, i) => ({ round: i + 1, value }));
    const last = data.length - 1;

    return (
        // White behind the heading and chart, since the panel's gradient turns blue at the bottom
        <div className="flex h-full flex-col gap-2 rounded-xl bg-white p-3">
            <div className="flex flex-row items-baseline gap-3">
                <span className="text-[1.2rem] font-semibold text-[#0078d7]">Skill level</span>
                <span className="text-[2rem] font-semibold text-[#0f172a]">{skill ?? "–"}</span>
                {formatTrend(trend)}
            </div>

            {data.length < 2 ? (
                <p className="text-slate-400">Not enough rounds for a graph yet.</p>
            ) : (
                // ResponsiveContainer fills its parent, so the parent needs a real height
                <div className="min-h-0 flex-1">
                    <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={data} margin={{ top: 8, right: 48, bottom: 0, left: 0 }}>
                            <CartesianGrid stroke={GRID} vertical={false} />
                            <XAxis dataKey="round" hide />
                            {/* Round out to clean steps of 100 so the ticks read easily */}
                            <YAxis
                                domain={[(min: number) => Math.floor(min / 100) * 100, (max: number) => Math.ceil(max / 100) * 100]}
                                tick={{ fill: MUTED, fontSize: 12 }}
                                axisLine={false}
                                tickLine={false}
                                width={48}
                            />
                            <Tooltip
                                formatter={(value) => [value, "Skill"]}
                                labelFormatter={(round) => `Round ${round}`}
                            />
                            <Line
                                dataKey="value"
                                stroke={LINE}
                                strokeWidth={2}
                                // Only the latest round gets a dot, the rest show on hover
                                dot={({ cx, cy, index }) =>
                                    index === last ? (
                                        <circle key="last" cx={cx} cy={cy} r={5} fill={LINE} stroke="#fff" strokeWidth={2} />
                                    ) : (
                                        <g key={index} />
                                    )
                                }
                                activeDot={{ r: 5, stroke: "#fff", strokeWidth: 2 }}
                                isAnimationActive={false}
                            >
                                {/* Only the latest value is labeled - the rest show on hover */}
                                <LabelList
                                    dataKey="value"
                                    content={({ x, y, value, index }) =>
                                        index === last ? (
                                            <text x={Number(x) + 10} y={Number(y)} dominantBaseline="middle" fontSize={14} fontWeight={600} fill="#0f172a">
                                                {value}
                                            </text>
                                        ) : null
                                    }
                                />
                            </Line>
                        </LineChart>
                    </ResponsiveContainer>
                </div>
            )}
        </div>
    );
}

// Same arrows as the skill table on the start page
function formatTrend(trend: number) {
    if (trend === 0) return <span className="text-slate-400">–</span>;

    return trend > 0 ? (
        <span className="text-green-600">▲ {trend}</span>
    ) : (
        <span className="text-red-600">▼ {Math.abs(trend)}</span>
    );
}
