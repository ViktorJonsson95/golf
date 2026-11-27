import React from 'react'
import Button from '@/components/Button'
import CourseRow from '@/components/CourseRow'

// Each nine-hole course splits into three 3-hole courses: A, B and C
const SECTIONS = [
    { label: "A", holes: [1, 2, 3] },
    { label: "B", holes: [4, 5, 6] },
    { label: "C", holes: [7, 8, 9] },
];

const Page = () => {
    return (
        <main className="flex min-h-0 flex-1 flex-col items-center gap-4 overflow-y-auto [--panel-padding:1rem]">
            {/* The longer rounds, which span several of the courses below */}
            <div className="h-4"></div>
            <div className="wii-panel flex w-full flex-row flex-wrap justify-center gap-4 p-4">
                <Button href="/courses/classic9hole">Classic nine-hole</Button>
                <Button href="/courses/resort9hole">Resort nine-hole</Button>
                <Button href="/courses/18hole">18-hole</Button>
            </div>

            {/* items-start: each panel is as tall as its own content instead of
                stretching to the tallest one */}
            <div className="flex w-full flex-col gap-4 md:flex-row md:items-start">
                <div className="wii-panel flex min-w-0 flex-1 flex-col items-center gap-3 p-4">
                    <h2 className="text-[1.2rem] font-semibold text-[#0078d7]">Classic</h2>
                    {SECTIONS.map(({ label, holes }) => (
                        <CourseRow key={label} href={`/courses/classic${label}`} label={label} prefix="WS_Golf" holes={holes} />
                    ))}
                </div>

                <div className="wii-panel flex min-w-0 flex-1 flex-col items-center gap-3 p-4 md:p-4">
                    <h2 className="text-[1.2rem] font-semibold text-[#0078d7]">Resort</h2>
                    {SECTIONS.map(({ label, holes }) => (
                        <CourseRow key={label} href={`/courses/resort${label}`} label={label} prefix="WSR_Golf" holes={holes} />
                    ))}
                </div>
            </div>

            {/* Centered under the two above, as wide as one of them (half the
                width minus half the gap between them) */}
            <div className="wii-panel flex w-full min-w-0 flex-col items-center gap-3 p-4 md:w-[calc(50%-0.5rem)]">
                <h2 className="text-[1.2rem] font-semibold text-[#0078d7]">Special</h2>
                <CourseRow href="/courses/special" prefix="WSR_Golf_Special" holes={[1, 2, 3]} />
            </div>
        </main>
    )
}

export default Page
