"use client";

import { useEffect, useRef } from "react";
import { cn } from "@/lib/utils";

interface HeroVideoProps {
  src: string;
  className?: string;
}

export function HeroVideo({ src, className }: HeroVideoProps) {
  const videoRef = useRef<HTMLVideoElement>(null);

  useEffect(() => {
    const video = videoRef.current;
    if (!video) {
      return;
    }
    video.muted = true;
    video.loop = true;
    const play = () => {
      void video.play().catch(() => undefined);
    };
    const handleEnded = () => {
      video.currentTime = 0;
      play();
    };
    video.addEventListener("ended", handleEnded);
    play();
    return () => {
      video.removeEventListener("ended", handleEnded);
    };
  }, [src]);

  return (
    <video
      ref={videoRef}
      className={cn("h-full w-full object-cover", className)}
      src={src}
      autoPlay
      loop
      muted
      playsInline
      preload="auto"
      aria-hidden="true"
      tabIndex={-1}
    />
  );
}
