"use client";

import { Button } from "@/components/ui/button";

export function PortalLinkButton({ label }: { label: string }) {
  return (
    <Button
      variant="outline"
      size="sm"
      onClick={() => {
        window.location.href = "/api/portal";
      }}
    >
      {label}
    </Button>
  );
}
