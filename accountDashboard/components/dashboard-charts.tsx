"use client";

import * as React from "react";
import { UsageChart } from "@/components/usage-chart";
import { CostChart } from "@/components/cost-chart";
import type { UsageDataPoint } from "@/components/usage-chart";
import type { CostDataPoint } from "@/components/cost-chart";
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
import { Button } from "@/components/ui/button";
import { Calendar } from "@/components/ui/calendar";
import { CalendarIcon } from "lucide-react";
import type { DateRange } from "react-day-picker";

function formatRangeLabel(from: Date, to: Date): string {
  const fmt = (d: Date) =>
    d.toLocaleDateString("en-US", { month: "short", day: "numeric" });
  return `${fmt(from)} – ${fmt(to)}`;
}

export function DashboardCharts() {
  const [preset, setPreset] = React.useState("30d");
  const [timezone, setTimezone] = React.useState<"local" | "utc">("local");
  const [customRange, setCustomRange] = React.useState<DateRange | undefined>(
    undefined
  );
  const [calendarOpen, setCalendarOpen] = React.useState(false);

  const usageData: UsageDataPoint[] = [];
  const costData: CostDataPoint[] = [];

  const today = new Date();
  const yearAgo = new Date(
    today.getFullYear() - 1,
    today.getMonth(),
    today.getDate()
  );

  return (
    <div className="flex flex-col gap-5">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1 rounded-lg border border-input p-0.5">
          <button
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
      <UsageChart data={usageData} />
      <CostChart data={costData} />
    </div>
  );
}
