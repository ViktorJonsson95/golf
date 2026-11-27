import { getMii } from "@/lib/miis";
import type { RankingEntry } from "@/lib/api";

// No "use client" needed - autoplaying muted video is handled entirely by
// the browser, so the whole podium renders on the server.

export default function Podium({ entries }: { entries: RankingEntry[] }) {
    const [first, second, third] = entries;

    // Left to right: second, first, third - so the winner stands in the
    // middle. filter covers having fewer than three players.
    const ordered = [
        { entry: second, place: 2 },
        { entry: first, place: 1 },
        { entry: third, place: 3 },
    ].filter((p) => p.entry);

    if (ordered.length === 0) return null;

    return (
        <div className="podium">
            {ordered.map(({ entry, place }) => {
                const mii = getMii(entry.player, place);

                return (
                    <div key={entry.player} className={`podium-place podium-${place}`}>
                        {mii && (
                            <div
                                className="podium-figure
                                "
                                // CSS custom properties aren't part of the CSSProperties
                                // type, so the cast is needed in TSX
                                style={{ "--feet": mii.feet } as React.CSSProperties}
                            >
                                <video className="podium-video " src={mii.video}
                                    autoPlay muted loop playsInline />
                            </div>
                        )}

                        <div className="podium-step">
                            <span className="podium-number">{place}</span>
                            <div className="flex flex-row align-center justify-center gap-2">
                                <span className="podium-name">{entry.player}</span>
                                <span className="podium-skill">{entry.skill}</span>
                            </div>

                        </div>
                    </div>
                );
            })}
        </div>
    );
}