"use client";

import { Button } from "@/components/ui/button";

const XL_BUTTON = "h-12 gap-2 rounded-lg px-8 text-base";

function scrollToVideo() {
  document
    .getElementById("video")
    ?.scrollIntoView({ behavior: "smooth", block: "center" });
}

export function HeroActions() {
  return (
    <div className="mt-8 flex flex-wrap justify-center gap-4">
      <Button
        type="button"
        variant="outline"
        className={XL_BUTTON}
        onClick={scrollToVideo}
      >
        See it in action
      </Button>
      <Button asChild variant="default" className={XL_BUTTON}>
        <a
          href="https://cal.com/oglynm/parashell-demo-introduction"
          target="_blank"
          rel="noopener noreferrer"
        >
          Request a demo
        </a>
      </Button>
    </div>
  );
}
