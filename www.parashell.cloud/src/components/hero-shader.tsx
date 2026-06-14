"use client";

import { ColorPanels } from "@paper-design/shaders-react";

export function HeroShader() {
  return (
    <div className="hero-shader" aria-hidden="true">
      <ColorPanels
        width={1280}
        height={720}
        colors={[
          "#41d3fb",
          "#ff711f",
          "#ffb700",
          "#66ff1f",
          "#8000ff",
          "#f266ff",
          "#dc2828",
        ]}
        colorBack="#ffffff00"
        density={1.6}
        angle1={0.3}
        angle2={0.3}
        length={3}
        edges
        blur={0.25}
        fadeIn={0.81}
        fadeOut={0.31}
        gradient={0}
        speed={0.5}
        rotation={112}
        offsetX={0.24}
      />
    </div>
  );
}
