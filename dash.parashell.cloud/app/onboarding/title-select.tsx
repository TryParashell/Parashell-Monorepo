"use client";

import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { TITLES } from "@/lib/titles";

export function TitleSelect({ invalid }: { invalid?: boolean }) {
  return (
    <Select name="title">
      <SelectTrigger aria-label="Title" aria-invalid={invalid}>
        <SelectValue placeholder="Title" />
      </SelectTrigger>
      <SelectContent alignItemWithTrigger={false}>
        {TITLES.map((title) => (
          <SelectItem key={title} value={title}>
            {title}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}
