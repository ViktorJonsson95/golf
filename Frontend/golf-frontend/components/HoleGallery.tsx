"use client";

import { useEffect, useState } from "react";
import { createPortal } from "react-dom";

// The hole maps in a row. Clicking one opens it larger in a Wii modal,
// which closes on the ×, a click outside the image, or Escape.
export default function HoleGallery({ holes }: { holes: string[] }) {
    const [open, setOpen] = useState<string | null>(null);

    useEffect(() => {
        if (!open) return;

        function handleKeyDown(e: KeyboardEvent) {
            if (e.key === "Escape") setOpen(null);
        }

        document.addEventListener("keydown", handleKeyDown);
        return () => document.removeEventListener("keydown", handleKeyDown);
    }, [open]);

    return (
        <>
            <div className="flex flex-row flex-wrap justify-center gap-3">
                {holes.map((src) => (
                    <button key={src} type="button" onClick={() => setOpen(src)}
                        aria-label="Show hole larger">
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={src} alt="" className="h-24 object-contain" />
                    </button>
                ))}
            </div>

            {/* Rendered straight into <body>: the panel around the gallery has a
                backdrop-filter, which would otherwise trap the fixed modal
                inside the panel instead of covering the screen */}
            {open && createPortal(
                <div className="wii-modal" onClick={() => setOpen(null)}>
                    {/* Clicks on the content itself should not close the modal */}
                    <div className="wii-modal-content" role="dialog" aria-modal="true"
                        onClick={(e) => e.stopPropagation()}>
                        <button type="button" className="wii-modal-close" aria-label="Close"
                            onClick={() => setOpen(null)}>
                            ×
                        </button>
                        {/* The width follows the image's own shape (about 4:5), so the
                            box fits the image with no empty space. 56dvh is 70% of
                            the screen height times 0.8; 90vw - 4rem is the widest
                            the modal's content can be inside its padding. */}
                        {/* eslint-disable-next-line @next/next/no-img-element */}
                        <img src={open} alt="" className="mx-auto h-auto w-[min(56dvh,calc(90vw-4rem))]" />
                    </div>
                </div>,
                document.body
            )}
        </>
    );
}
