import { PricingCard } from "@/components/pricing/pricing-card";
import { pricingTiers } from "@/lib/pricing";

export function PricingGrid() {
  return (
    <div className="grid grid-cols-1 gap-6 md:grid-cols-2 xl:grid-cols-4">
      {pricingTiers.map((tier) => (
        <PricingCard key={tier.slug} tier={tier} />
      ))}
    </div>
  );
}
