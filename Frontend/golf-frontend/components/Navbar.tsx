import React from 'react'
import Button from './Button'
import ThemeToggle from './ThemeToggle'

// wii-ui.css is not in a Tailwind layer, so it beats Tailwind's utilities.
// The ! marks the utilities that have to override the kit's padding and
// font size on .wii-navbar and .wii-btn.
const NAV_BTN = "gap-0! px-3! py-2! sm:gap-2! sm:px-5! lg:px-10! lg:py-3!";

// On a phone the buttons only show their icons. The labels stay for
// screen readers, and come back from sm upwards.
const LABEL = "sr-only sm:not-sr-only";

const Navbar = () => {
    return (
        <nav className="wii-navbar gap-2 px-3! py-2! sm:px-6! lg:max-h-[10vh] lg:px-8! lg:py-[1.2rem]!">
            {/* The page links sit together on the left; the navbar's
                space-between pushes the theme toggle to the right */}
            <div className="flex items-center gap-2 sm:gap-4">
                <Button href="/" icon="/wii/icons/home.png" className={NAV_BTN}><span className={LABEL}>Home</span></Button>
                <Button href="/players" icon="/wii/icons/users.png" className={NAV_BTN}><span className={LABEL}>Players</span></Button>
                <Button href="/courses" icon="/wii/icons/worldmap.png" className={NAV_BTN}><span className={LABEL}>Courses</span></Button>
            </div>
            <ThemeToggle />
        </nav>
    )
}

export default Navbar
