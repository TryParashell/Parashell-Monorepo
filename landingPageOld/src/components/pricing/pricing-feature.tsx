import { Check } from "lucide-react";

export function PricingFeature({ children }: { children: React.ReactNode }) {
  return (
    <li className="flex items-start gap-3">
      <Check size={16} aria-hidden className="mt-0.5 shrink-0 text-primary" />
      <span className="text-sm text-muted-foreground">{children}</span>
    </li>
  );
}
