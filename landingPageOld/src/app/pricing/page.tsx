import { PricingGrid } from "@/components/pricing/pricing-grid";
import { Highlighter } from "@/components/ui/highlighter";

export default function Pricing() {
  return (
    <main className="page-shell py-24">
      <h1 className="page-heading">
        Start{" "}
        <Highlighter action="highlight" color="#87CEFA">
          free
        </Highlighter>
        . Scale when your{" "}
        <Highlighter action="underline" color="#FF9800">
          assemblies
        </Highlighter>{" "}
        do.
      </h1>
      <p className="mx-auto mb-16 max-w-2xl text-center text-muted-foreground">
        Every plan includes monthly credits and AI-driven CAD. Upgrade for
        frontier models, more parametric exports, and pay-as-you-go headroom.
        Credits roll into real work, never wasted seats.
      </p>
      <PricingGrid />
    </main>
  );
}
