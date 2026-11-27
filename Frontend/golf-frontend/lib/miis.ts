// Mii videos, one per player and podium place.
//
// `feet` is the empty transparent space below the feet in the clip, as a
// share of the video width. It differs per recording - a victory pose
// stands differently than a slumped third place - so each video has its
// own value.
//
// A player without an entry renders without a figure - the step still shows.

export type Mii = {
    video: string;
    feet: string;
};

const FEET: Record<string, string> = {
    "Mackan-1": "14%",
    "Mackan-2": "13%",
    "Mackan-3": "12%",

    "ulrika-1": "21%",
    "ulrika-2": "21%",
    "ulrika-3": "21%",

    "Shaggy-1": "16%",
    "Shaggy-2": "15%",
    "Shaggy-3": "15%",

    "Toni-1": "18%",
    "Toni-2": "18%",
    "Toni-3": "18%",

    "Simon-1": "11%",
    "Simon-2": "22%",
    "Simon-3": "22%",

    "voldemo-1": "6%",
    "voldemo-2": "13%",
    "voldemo-3": "13%",

    "Bingel-1": "15%",
    "Bingel-2": "15%",
    "Bingel-3": "15%",

    "hola-1": "11%",
    "hola-2": "12%",
    "hola-3": "12%",
};

export function getMii(player: string, place: number): Mii | undefined {
    const key = `${player}-${place}`;
    const feet = FEET[key];
    if (feet === undefined) return undefined;

    return { video: `/miis/${key}.webm`, feet };
}