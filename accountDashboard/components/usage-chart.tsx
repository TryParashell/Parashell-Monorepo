"use client";

import * as React from "react";
import { Bar, BarChart, CartesianGrid, XAxis } from "recharts";
import type { Props as RectangleProps } from "recharts/types/shape/Rectangle";

import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import {
  ChartContainer,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";

export type UsageDataPoint = {
  date: string;
  inputTokens: number;
  outputTokens: number;
  traces: number;
  observations: number;
  isToday?: boolean;
};

const chartConfig = {
  inputTokens: {
    label: "Input",
    color: "oklch(0.82 0.12 155)",
  },
  outputTokens: {
    label: "Output",
    color: "oklch(0.82 0.1 250)",
  },
  traces: {
    label: "Requests",
    color: "oklch(0.62 0.14 155)",
  },
  observations: {
    label: "Generations",
    color: "oklch(0.62 0.12 250)",
  },
} satisfies ChartConfig;

const viewKeys = {
  tokens: ["inputTokens", "outputTokens"],
  requests: ["traces", "observations"],
} satisfies Record<string, (keyof typeof chartConfig)[]>;

function HatchBar(props: RectangleProps & { payload?: { isToday?: boolean } }) {
  const { x, y, width, height, fill, payload } = props;
  if (x == null || y == null || width == null || height == null || !fill) {
    return null;
  }
  if (payload?.isToday) {
    return (
      <g>
        <rect
          x={x}
          y={y}
          width={width}
          height={height}
          fill={fill}
          opacity={0.35}
        />
        <rect x={x} y={y} width={width} height={height} fill="url(#hatch)" />
      </g>
    );
  }
  return <rect x={x} y={y} width={width} height={height} fill={fill} />;
}

export function UsageChart({ data }: { data: UsageDataPoint[] }) {
  const [activeView, setActiveView] = React.useState<"tokens" | "requests">(
    "tokens",
  );

  const totals = React.useMemo(
    () => ({
      tokens: data.reduce(
        (acc, curr) => acc + curr.inputTokens + curr.outputTokens,
        0,
      ),
      requests: data.reduce(
        (acc, curr) => acc + curr.traces + curr.observations,
        0,
      ),
    }),
    [data],
  );

  const [bottomKey, topKey] = viewKeys[activeView];

  return (
    <Card className="py-0 pb-4">
      <CardHeader className="flex flex-col items-stretch border-b !p-0 sm:flex-row">
        <div className="flex flex-1 flex-col justify-center gap-1 px-6 pt-4 pb-3 sm:!py-0">
          <CardTitle>Usage</CardTitle>
        </div>
        <div className="flex">
          {(["tokens", "requests"] as const).map((key) => (
            <button
              key={key}
              type="button"
              data-active={activeView === key}
              className="relative z-30 flex flex-1 flex-col justify-center gap-1 border-t px-6 py-4 text-left cursor-pointer even:border-l data-[active=true]:bg-muted/50 sm:border-t-0 sm:border-l sm:px-8 sm:py-6"
              onClick={() => setActiveView(key)}
            >
              <span className="text-xs text-muted-foreground">
                {key === "tokens" ? "Tokens" : "Requests"}
              </span>
              <span className="text-lg leading-none font-bold sm:text-3xl">
                {totals[key].toLocaleString()}
              </span>
            </button>
          ))}
        </div>
      </CardHeader>
      <CardContent className="px-2 sm:p-6">
        {data.length === 0 ? (
          <div className="flex h-[250px] items-center justify-center text-sm text-muted-foreground">
            No data for the selected time period
          </div>
        ) : (
          <ChartContainer
            config={chartConfig}
            className="aspect-auto h-[250px] w-full"
          >
            <BarChart
              accessibilityLayer
              data={data}
              margin={{ left: 12, right: 12 }}
            >
              <defs>
                <pattern
                  id="hatch"
                  patternUnits="userSpaceOnUse"
                  width="6"
                  height="6"
                  patternTransform="rotate(45)"
                >
                  <line
                    x1="0"
                    y1="0"
                    x2="0"
                    y2="6"
                    stroke="currentColor"
                    strokeWidth="1.5"
                    opacity="0.3"
                  />
                </pattern>
              </defs>
              <CartesianGrid vertical={false} />
              <XAxis
                dataKey="date"
                tickLine={false}
                axisLine={false}
                tickMargin={8}
                minTickGap={32}
                tickFormatter={(value) => {
                  if (value.includes(":")) return value;
                  const date = new Date(value);
                  return date.toLocaleDateString("en-US", {
                    month: "short",
                    day: "numeric",
                  });
                }}
              />
              <ChartTooltip
                content={
                  <ChartTooltipContent
                    className="w-[150px]"
                    labelFormatter={(value) => {
                      if (String(value).includes(":")) return String(value);
                      return new Date(value).toLocaleDateString("en-US", {
                        month: "short",
                        day: "numeric",
                        year: "numeric",
                      });
                    }}
                  />
                }
              />
              <Bar
                dataKey={bottomKey}
                stackId="usage"
                fill={`var(--color-${bottomKey})`}
                shape={<HatchBar />}
              />
              <Bar
                dataKey={topKey}
                stackId="usage"
                fill={`var(--color-${topKey})`}
                shape={<HatchBar />}
              />
            </BarChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  );
}
