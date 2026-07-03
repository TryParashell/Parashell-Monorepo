import { Button } from "@/components/ui/button";

const WAITLIST_URL = "https://forms.gle/NmD4uoE63Nsz3bBX9";

export function WaitlistButton() {
  return (
    <Button asChild variant="outline" size="sm">
      <a href={WAITLIST_URL} target="_blank" rel="noopener noreferrer">
        Waitlist
      </a>
    </Button>
  );
}
