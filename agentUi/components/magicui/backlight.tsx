"use client";

import { useId, type ReactElement } from "react";

type BacklightProps = {
  children?: ReactElement;
  className?: string;
  blur?: number;
  saturate?: number;
  active?: boolean;
};

export function Backlight({
  blur = 20,
  saturate = 4,
  active = true,
  children,
  className,
}: BacklightProps) {
  const id = useId();

  return (
    <div className={className}>
      <svg width="0" height="0" aria-hidden="true">
        <filter id={id} y="-50%" x="-50%" width="200%" height="200%">
          <feGaussianBlur
            in="SourceGraphic"
            stdDeviation={blur}
            result="blurred"
          ></feGaussianBlur>
          <feColorMatrix
            type="saturate"
            in="blurred"
            values={String(saturate)}
          ></feColorMatrix>
          <feComposite in="SourceGraphic" operator="over"></feComposite>
        </filter>
      </svg>

      <div
        style={{ filter: active ? `url(#${id})` : undefined }}
        className="transition-[filter] duration-300"
      >
        {children}
      </div>
    </div>
  );
}
