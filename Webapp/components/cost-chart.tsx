"use client";

import { Area, AreaChart, CartesianGrid, XAxis } from "recharts";

import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  ChartContainer,
  ChartLegend,
  ChartLegendContent,
  ChartTooltip,
  ChartTooltipContent,
  type ChartConfig,
} from "@/components/ui/chart";

export type CostDataPoint = {
  date: string;
  agent: number;
  quickComplete: number;
};

const chartConfig = {
  agent: {
    label: "Agent",
    color: "oklch(0.82 0.12 155)",
  },
  quickComplete: {
    label: "QC",
    color: "oklch(0.82 0.1 250)",
  },
} satisfies ChartConfig;

export function CostChart({ data }: { data: CostDataPoint[] }) {
  return (
    <Card className="pt-0">
      <CardHeader className="flex items-center gap-2 space-y-0 border-b py-5 sm:flex-row">
        <div className="grid flex-1 gap-1">
          <CardTitle>Cost per Session</CardTitle>
        </div>
      </CardHeader>
      <CardContent className="px-2 pt-4 sm:px-6 sm:pt-6">
        {data.length === 0 ? (
          <div className="flex h-[250px] items-center justify-center text-sm text-muted-foreground">
            No data for the selected time period
          </div>
        ) : (
          <ChartContainer
            config={chartConfig}
            className="aspect-auto h-[250px] w-full"
          >
            <AreaChart data={data}>
              <defs>
                <linearGradient id="fillAgent" x1="0" y1="0" x2="0" y2="1">
                  <stop
                    offset="5%"
                    stopColor="var(--color-agent)"
                    stopOpacity={0.8}
                  />
                  <stop
                    offset="95%"
                    stopColor="var(--color-agent)"
                    stopOpacity={0.1}
                  />
                </linearGradient>
                <linearGradient id="fillQuickComplete" x1="0" y1="0" x2="0" y2="1">
                  <stop
                    offset="5%"
                    stopColor="var(--color-quickComplete)"
                    stopOpacity={0.8}
                  />
                  <stop
                    offset="95%"
                    stopColor="var(--color-quickComplete)"
                    stopOpacity={0.1}
                  />
                </linearGradient>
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
                cursor={false}
                content={
                  <ChartTooltipContent
                    labelFormatter={(value) => {
                      if (String(value).includes(":")) return String(value);
                      return new Date(value).toLocaleDateString("en-US", {
                        month: "short",
                        day: "numeric",
                        year: "numeric",
                      });
                    }}
                    formatter={(value, name) => {
                      const label =
                        name === "agent" ? "Agent" : "QC";
                      return [`${Number(value).toFixed(2)}`, label];
                    }}
                    indicator="dot"
                  />
                }
              />
              <Area
                dataKey="quickComplete"
                type="natural"
                fill="url(#fillQuickComplete)"
                stroke="var(--color-quickComplete)"
                stackId="cost"
              />
              <Area
                dataKey="agent"
                type="natural"
                fill="url(#fillAgent)"
                stroke="var(--color-agent)"
                stackId="cost"
              />
              <ChartLegend content={<ChartLegendContent />} />
            </AreaChart>
          </ChartContainer>
        )}
      </CardContent>
    </Card>
  );
}

