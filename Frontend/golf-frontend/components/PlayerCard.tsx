import Link from "next/link";

type Props = {
    name: string;
};

export default function PlayerCard({ name }: Props) {
    return (
        <Link href={`/players/${name}`} className="flex flex-col items-center gap-2">
            <img src={`/miis/${name}_headshot.png`} alt="" className="wii-hover aspect-square w-full lg:w-[12vw] rounded-3xl border-2 border-[#bde3ff] bg-white object-contain shadow-md" />
            <span className="wii-panel-text text-base font-semibold lg:text-[1.2rem] text-[#0078d7]">{name}</span>
        </Link>
    );
}
