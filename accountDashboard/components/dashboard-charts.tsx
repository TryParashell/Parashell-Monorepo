"use client";

import * as React from "react";
import { UsageChart } from "@/components/usage-chart";
import { CostChart } from "@/components/cost-chart";
import type { UsageDataPoint } from "@/components/usage-chart";
import type { CostDataPoint } from "@/components/cost-chart";
import { useUsage } from "@/hooks/use-usage";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Skeleton } from "@/components/ui/skeleton";
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { CalendarIcon, TriangleAlert } from "lucide-react";
import type { DateRange } from "react-day-picker";

const PRESET_DAYS: Record<string, number> = {
  "1d": 1,
  "7d": 7,
  "30d": 30,
};

function formatRangeLabel(from: Date, to: Date): string {
  const fmt = (d: Date) =>
    d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  return `${fmt(from)} – ${fmt(to)}`;
}

function resolveWindow(
  preset: string,
  customRange: DateRange | undefined,
): { from: string; to: string } {
  if (preset === "custom" && customRange?.from && customRange?.to) {
    const from = new Date(customRange.from);
    from.setHours(0, 0, 0, 0);
    const to = new Date(customRange.to);
    to.setHours(23, 59, 59, 999);
    return { from: from.toISOString(), to: to.toISOString() };
  }

  const days = PRESET_DAYS[preset] ?? 30;
  const to = new Date();
  const from = new Date(to.getTime() - days * 24 * 60 * 60 * 1000);
  return { from: from.toISOString(), to: to.toISOString() };
}

export function DashboardCharts() {
  const [preset, setPreset] = React.useState("30d");
  const [timezone, setTimezone] = React.useState<"local" | "utc">("local");
  const [customRange, setCustomRange] = React.useState<DateRange | undefined>(
    undefined,
  );
  const [calendarOpen, setCalendarOpen] = React.useState(false);

  const { from, to } = React.useMemo(
    () => resolveWindow(preset, customRange),
    [preset, customRange],
  );

  const { data, loading, error } = useUsage(from, to);

  const usageData: UsageDataPoint[] = React.useMemo(
    () =>
      (data?.daily ?? []).map((day) => ({
        date: day.date,
        inputTokens: day.inputTokens,
        outputTokens: day.outputTokens,
        traces: day.traces,
        observations: day.observations,
      })),
    [data],
  );

  const costData: CostDataPoint[] = React.useMemo(
    () =>
      (data?.daily ?? []).map((day) => ({
        date: day.date,
        cost: day.cost,
      })),
    [data],
  );

  const today = new Date();
  const yearAgo = new Date(
    today.getFullYear() - 1,
    today.getMonth(),
    today.getDate(),
  );

  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1 rounded-lg border border-input p-0.5">
          <button
            type="button"
            className={`rounded-md px-2.5 py-1 text-xs font-medium cursor-pointer transition-colors ${
              timezone === "local"
                ? "bg-accent text-accent-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
            onClick={() => setTimezone("local")}
          >
            Local
          </button>
          <button
            type="button"
            className={`rounded-md px-2.5 py-1 text-xs font-medium cursor-pointer transition-colors ${
              timezone === "utc"
                ? "bg-accent text-accent-foreground"
                : "text-muted-foreground hover:text-foreground"
            }`}
            onClick={() => setTimezone("utc")}
          >
            UTC
          </button>
        </div>
        <div className="flex items-center gap-2">
          <Select
            value={preset}
            onValueChange={(val) => {
              if (val !== "custom") {
                setCustomRange(undefined);
              }
              setPreset(val as string);
            }}
          >
            <SelectTrigger className="w-[140px]">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="1d">Last 24 hours</SelectItem>
              <SelectItem value="7d">Last 7 days</SelectItem>
              <SelectItem value="30d">Last 30 days</SelectItem>
              {preset === "custom" && (
                <SelectItem value="custom">
                  {customRange?.from && customRange?.to
                    ? formatRangeLabel(customRange.from, customRange.to)
                    : "Custom"}
                </SelectItem>
              )}
            </SelectContent>
          </Select>
          <Popover open={calendarOpen} onOpenChange={setCalendarOpen}>
            <PopoverTrigger
              render={
                <Button variant="outline" size="icon" className="size-8">
                  <CalendarIcon className="size-4" />
                </Button>
              }
            />
            <PopoverContent className="w-auto p-0" align="end">
              <Calendar
                mode="range"
                selected={customRange}
                onSelect={(range) => {
                  setCustomRange(range);
                  if (range?.from && range?.to) {
                    setPreset("custom");
                    setCalendarOpen(false);
                  }
                }}
                disabled={{ after: today, before: yearAgo }}
                defaultMonth={
                  new Date(today.getFullYear(), today.getMonth() - 1, 1)
                }
                numberOfMonths={2}
              />
            </PopoverContent>
          </Popover>
        </div>
      </div>
      {error ? (
        <Alert variant="destructive">
          <TriangleAlert />
          <AlertTitle>Unable to load usage</AlertTitle>
          <AlertDescription>{error}</AlertDescription>
        </Alert>
      ) : loading ? (
        <>
          <Skeleton className="h-[366px] w-full rounded-xl" />
          <Skeleton className="h-[366px] w-full rounded-xl" />
        </>
      ) : (
        <>
          <UsageChart data={usageData} />
          <CostChart data={costData} />
        </>
      )}
    </div>
  );
}
