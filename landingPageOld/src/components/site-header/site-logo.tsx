import Link from "next/link";
import { ParashellLogo } from "@/components/site-header/parashell-logo";

export function SiteLogo() {
  return (
    <Link
      href="/"
      aria-label="Parashell home"
      className="flex items-center gap-2 rounded-lg outline-none focus-visible:ring-3 focus-visible:ring-ring/50"
    >
      <ParashellLogo className="size-8 text-foreground" />
    </Link>
  );
}
