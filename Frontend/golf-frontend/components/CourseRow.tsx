import Link from "next/link";

type Props = {
    href: string;
    // A, B or C. Special has a single row and no letter.
    label?: string;
    // Image file prefix: "WS_Golf" for Classic, "WSR_Golf" for Resort,
    // "WSR_Golf_Special" for Special
    prefix: string;
    holes: number[];
};

export default function CourseRow({ href, label = "", prefix, holes }: Props) {
    return (
        <Link href={href} className="wii-hover flex h-24 w-full min-w-0 flex-row items-center gap-2 sm:gap-3 md:h-40 border-4 border-[#bde3ff] rounded-lg p-2 sm:p-4">
            {/* Kept even without a letter, so the images line up with the
                rows in the other panels */}
            <span className="w-6 text-[1.2rem] font-semibold text-[#0078d7]">{label}</span>
            {holes.map((hole) => (
                <img key={hole} src={`/holes/${prefix}_hole_${hole}_map.png`} alt={`Hole ${hole}`} className="h-full min-w-0 flex-1 object-contain" />
            ))}
        </Link>
    );
}
