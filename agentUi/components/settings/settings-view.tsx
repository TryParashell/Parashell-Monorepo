"use client";

import { useRouter } from "next/navigation";
import { ArrowLeft } from "@phosphor-icons/react/dist/csr/ArrowLeft";
import { Wrench } from "@phosphor-icons/react/dist/csr/Wrench";

import { Button } from "@/components/ui/button";
import {
  Empty,
  EmptyContent,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
} from "@/components/ui/empty";

export function SettingsView() {
  const router = useRouter();

  return (
    <div className="flex h-svh flex-col overflow-hidden bg-background text-sm">
      <div className="flex h-9 shrink-0 items-center gap-2 border-b px-3">
        <Button
          variant="ghost"
          size="icon"
          className="size-7 rounded-full"
          aria-label="Back to chat"
          onClick={() => router.push("/")}
        >
          <ArrowLeft weight="regular" className="size-4" />
        </Button>
        <span className="text-foreground">Settings</span>
      </div>
      <div className="flex flex-1 items-center justify-center overflow-y-auto p-6">
        <Empty className="border-none">
          <EmptyHeader>
            <EmptyMedia variant="icon">
              <Wrench weight="regular" />
            </EmptyMedia>
            <EmptyTitle>Nothing here yet!</EmptyTitle>
          </EmptyHeader>
          <EmptyContent>
            <Button variant="outline" onClick={() => router.push("/")}>
              Back to chat
            </Button>
          </EmptyContent>
        </Empty>
      </div>
    </div>
  );
}
