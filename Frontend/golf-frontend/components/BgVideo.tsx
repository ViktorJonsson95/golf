"use client";

import { useEffect, useRef, useSyncExternalStore } from "react";

// Still image is used as fallback for browsers that don't support video, and for when the video isnt loaded yet.
function canShowVideo() {
  const conn = (navigator as any).connection;

  const saveData = conn?.saveData === true;
  const slowNetwork = /2g|3g/.test(conn?.effectiveType ?? "");
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;

  return !saveData && !slowNetwork && !reducedMotion;
}

// The answer never changes while the page is open, so there is nothing to subscribe to
function subscribe() {
  return () => { };
}


export default function BgVideo() {
  // The server knows nothing about the browser, so it always assumes
  // the still image. The browser decides for itself once mounted.
  const showVideo = useSyncExternalStore(subscribe, canShowVideo, () => false);
  const videoRef = useRef<HTMLVideoElement>(null);

  // Stop playback while the tab is in the background
  useEffect(() => {
    if (!showVideo) return;

    function handleVisibilityChange() {
      const video = videoRef.current;
      if (!video) return;

      if (document.hidden) {
        video.pause();
      } else {
        // play() rejects if the browser blocks autoplay - nothing to do
        video.play().catch(() => { });
      }
    }

    document.addEventListener("visibilitychange", handleVisibilityChange);
    return () =>
      document.removeEventListener("visibilitychange", handleVisibilityChange);
  }, [showVideo]);

  return (
    <div className="bg">
      {showVideo ? (
        <video ref={videoRef} autoPlay muted loop playsInline
          preload="metadata" poster="/bg-poster.jpg">
          <source src="/bg.webm" type="video/webm" />
        </video>
      ) : (
        // eslint-disable-next-line @next/next/no-img-element
        <img src="/bg-poster.jpg" alt="" />
      )}
    </div>
  );
}
