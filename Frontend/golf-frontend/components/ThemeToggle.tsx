"use client";

import { useSyncExternalStore } from "react";

// Turns the blue theme in wii-theme.css on and off by setting
// data-theme="blue" on <html>. The choice is saved in the browser, and a
// script in layout.tsx applies it before the page is drawn, so it doesn't
// flash the wrong theme on load.

// Also written out in the script in layout.tsx - a server component
// can't import a value from a client file
const THEME_KEY = "wii-theme";

// The attribute on <html> is the source of truth. Components that read it
// are told when it changes through these listeners.
const listeners = new Set<() => void>();

function subscribe(listener: () => void) {
    listeners.add(listener);
    return () => listeners.delete(listener);
}

function isBlue() {
    return document.documentElement.dataset.theme === "blue";
}

export default function ThemeToggle() {
    // The server can't see the attribute, so it assumes the theme is off
    const blue = useSyncExternalStore(subscribe, isBlue, () => false);

    function toggle() {
        const next = !blue;
        if (next) {
            document.documentElement.dataset.theme = "blue";
        } else {
            delete document.documentElement.dataset.theme;
        }

        // Storage can be blocked, e.g. in a private window. The toggle
        // still works, it just isn't remembered.
        try {
            localStorage.setItem(THEME_KEY, next ? "blue" : "");
        } catch { }

        listeners.forEach((listener) => listener());
    }

    return (
        <button onClick={toggle} className="wii-btn inline-flex items-center gap-2 px-3! py-2! text-base! sm:px-5! lg:px-10! lg:py-3! lg:text-[1.2rem]!">
            {/* "Blue: on" on a phone, the full label from sm upwards */}
            Blue<span className="sr-only sm:not-sr-only">&nbsp;theme</span>: {blue ? "on" : "off"}
        </button>
    );
}
