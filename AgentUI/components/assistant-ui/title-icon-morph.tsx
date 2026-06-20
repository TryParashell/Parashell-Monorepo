"use client";

import * as React from "react";

import { TitleIconLayer } from "@/components/assistant-ui/title-icon-layer";

export function TitleIconMorph({ iconName }: { iconName: string }) {
  const [layers, setLayers] = React.useState<
    { key: number; name: string; out?: boolean }[]
  >(() => [{ key: 0, name: iconName }]);
  const keyRef = React.useRef(0);
  const prevRef = React.useRef(iconName);

  React.useEffect(() => {
    if (iconName === prevRef.current) return;
    prevRef.current = iconName;
    keyRef.current += 1;
    const nextKey = keyRef.current;
    setLayers((current) => [
      ...current.map((layer) => ({ ...layer, out: true })),
      { key: nextKey, name: iconName },
    ]);
    const timer = setTimeout(() => {
      setLayers([{ key: nextKey, name: iconName }]);
    }, 300);
    return () => clearTimeout(timer);
  }, [iconName]);

  return (
    <span className="relative size-4">
      {layers.map((layer) => (
        <TitleIconLayer key={layer.key} name={layer.name} out={layer.out} />
      ))}
    </span>
  );
}
