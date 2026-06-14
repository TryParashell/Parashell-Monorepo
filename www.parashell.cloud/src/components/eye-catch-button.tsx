"use client";

import * as React from "react";
import Link from "next/link";

import { cn } from "@/lib/utils";
import { Button } from "@/components/ui/button";

const NEON_COLOR_CLASSES = {
  teal: "bg-teal text-black hover:bg-teal",
  orange: "bg-orange text-black hover:bg-orange",
  yellow: "bg-yellow text-black hover:bg-yellow",
  green: "bg-green text-black hover:bg-green",
  purple: "bg-purple text-white hover:bg-purple",
  pink: "bg-pink text-black hover:bg-pink",
} as const;

type NeonColor = keyof typeof NEON_COLOR_CLASSES;

const NEON_COLORS = Object.keys(NEON_COLOR_CLASSES) as NeonColor[];

function pickNeonColor(exclude?: NeonColor): NeonColor {
  const pool =
    exclude && NEON_COLORS.length > 1
      ? NEON_COLORS.filter((color) => color !== exclude)
      : NEON_COLORS;
  return pool[Math.floor(Math.random() * pool.length)];
}

type EyeCatchButtonProps = Omit<
  React.ComponentProps<typeof Button>,
  "asChild" | "variant"
> & {
  icon?: React.ReactNode;
  href?: string;
};

export function EyeCatchButton({
  className,
  children,
  icon,
  href,
  ...props
}: EyeCatchButtonProps) {
  const [color, setColor] = React.useState<NeonColor>(NEON_COLORS[0]);

  React.useEffect(() => {
    setColor((current) => pickNeonColor(current));
  }, []);

  const classes = cn(
    "w-full justify-between rounded-lg text-left font-medium transition-opacity duration-16ms hover:opacity-70",
    NEON_COLOR_CLASSES[color],
    className,
  );

  const content = (
    <>
      <span className="truncate">{children}</span>
      {icon ? (
        <span className="inline-flex shrink-0 items-center" aria-hidden="true">
          {icon}
        </span>
      ) : null}
    </>
  );

  if (href) {
    return (
      <Button asChild className={classes} {...props}>
        <Link href={href}>{content}</Link>
      </Button>
    );
  }

  return (
    <Button className={classes} {...props}>
      {content}
    </Button>
  );
}
