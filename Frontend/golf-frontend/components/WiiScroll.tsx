"use client";

import { useCallback, useEffect, useLayoutEffect, useRef, useState } from "react";

// A native scrollbar always takes up its own strip next to the content, so
// it can't sit on top of the panel. Here the native one is hidden and a
// Wii-styled scrollbar is drawn over the content instead, kept in sync with
// the scroll position and draggable like the real thing.
//
// Scrolling has to stay cheap, so a scroll does as little as possible: it
// reads the scroll position and moves the thumb with a transform, straight
// on the element. No React state, no re-render, and no layout - the sizes
// it needs are measured only when something changes size.

// Keeps the track away from the panel's rounded corners
const INSET = 14;
// A very long list would otherwise make the thumb too small to grab
const MIN_THUMB = 32;

// What one axis needs while scrolling, measured ahead of time
type Axis = {
    /** Thumb length in pixels */
    size: number;
    /** How far the content can scroll */
    range: number;
    /** How far the thumb can move along the track */
    free: number;
} | null;

export default function WiiScroll({
    children,
    className = "",
}: {
    children: React.ReactNode;
    className?: string;
}) {
    const viewportRef = useRef<HTMLDivElement>(null);
    const thumbYRef = useRef<HTMLDivElement>(null);
    const thumbXRef = useRef<HTMLDivElement>(null);

    // Read on every scroll, so kept in a ref - changing it re-renders nothing
    const axes = useRef<{ x: Axis; y: Axis }>({ x: null, y: null });

    // Only the thumb sizes are state: they decide whether a scrollbar is
    // drawn at all, and they change on resize, not on scroll
    const [sizes, setSizes] = useState<{ x: number | null; y: number | null }>({ x: null, y: null });

    // Moves the thumbs to match the scroll position. Runs on every scroll.
    const position = useCallback(() => {
        const el = viewportRef.current;
        if (!el) return;

        const { x, y } = axes.current;
        if (y && thumbYRef.current) {
            thumbYRef.current.style.transform = `translateY(${(el.scrollTop / y.range) * y.free}px)`;
        }
        if (x && thumbXRef.current) {
            thumbXRef.current.style.transform = `translateX(${(el.scrollLeft / x.range) * x.free}px)`;
        }
    }, []);

    // Measures both axes. Runs when the viewport or its content changes size.
    const measure = useCallback(() => {
        const el = viewportRef.current;
        if (!el) return;

        const y = measureAxis(el.scrollHeight, el.clientHeight);
        const x = measureAxis(el.scrollWidth, el.clientWidth);
        axes.current = { x, y };

        const next = { x: x?.size ?? null, y: y?.size ?? null };
        // Same sizes as before means nothing to redraw
        setSizes((prev) => (prev.x === next.x && prev.y === next.y ? prev : next));
        position();
    }, [position]);

    // Content can change size without a scroll event (data loading, window
    // resizing), so watch both the viewport and what is inside it
    useEffect(() => {
        const el = viewportRef.current;
        if (!el) return;

        measure();
        const observer = new ResizeObserver(measure);
        observer.observe(el);
        for (const child of Array.from(el.children)) observer.observe(child);

        // Passive tells the browser the handler never cancels the scroll, so
        // it can scroll without waiting for it
        el.addEventListener("scroll", position, { passive: true });

        return () => {
            observer.disconnect();
            el.removeEventListener("scroll", position);
        };
    }, [measure, position]);

    // A thumb that just appeared has no transform yet - place it before the
    // browser draws it
    useLayoutEffect(() => {
        position();
    }, [sizes, position]);

    function startDrag(axis: "x" | "y", e: React.PointerEvent<HTMLDivElement>) {
        const el = viewportRef.current;
        const bar = axes.current[axis];
        if (!el || !bar) return;

        e.preventDefault();
        const thumb = e.currentTarget;
        thumb.setPointerCapture(e.pointerId);

        const start = axis === "y" ? e.clientY : e.clientX;
        const startScroll = axis === "y" ? el.scrollTop : el.scrollLeft;

        // How far the content moves for each pixel the thumb is dragged
        const ratio = bar.range / bar.free;

        // Setting the scroll position fires a scroll event, which moves the
        // thumb - so dragging only has to scroll
        function move(ev: PointerEvent) {
            const delta = (axis === "y" ? ev.clientY : ev.clientX) - start;
            if (axis === "y") el!.scrollTop = startScroll + delta * ratio;
            else el!.scrollLeft = startScroll + delta * ratio;
        }

        function stop() {
            thumb.removeEventListener("pointermove", move);
            thumb.removeEventListener("pointerup", stop);
        }

        thumb.addEventListener("pointermove", move);
        thumb.addEventListener("pointerup", stop);
    }

    return (
        <div className={`wii-panel relative overflow-hidden ${className}`}>
            <div ref={viewportRef} className="wii-scroll-viewport h-full w-full overflow-auto">
                {children}
            </div>

            {sizes.y !== null && (
                <div className="wii-scroll-track wii-scroll-track-y">
                    <div
                        ref={thumbYRef}
                        className="wii-scroll-thumb"
                        style={{ height: sizes.y }}
                        onPointerDown={(e) => startDrag("y", e)}
                    />
                </div>
            )}

            {sizes.x !== null && (
                <div className="wii-scroll-track wii-scroll-track-x">
                    <div
                        ref={thumbXRef}
                        className="wii-scroll-thumb"
                        style={{ width: sizes.x }}
                        onPointerDown={(e) => startDrag("x", e)}
                    />
                </div>
            )}
        </div>
    );
}

// Thumb size and how far it and the content can move along one axis, or
// null when everything fits and there is nothing to scroll
function measureAxis(content: number, visible: number): Axis {
    if (content <= visible) return null;

    const track = visible - 2 * INSET;
    const size = Math.max(MIN_THUMB, track * (visible / content));

    return { size, range: content - visible, free: track - size };
}
