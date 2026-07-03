import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Separator } from "@/components/ui/separator";
import { PricingFeature } from "@/components/pricing/pricing-feature";
import { cn } from "@/lib/utils";
import type { PricingTier } from "@/lib/pricing";

const WAITLIST_URL = "https://forms.gle/NmD4uoE63Nsz3bBX9";

export function PricingCard({ tier }: { tier: PricingTier }) {
  return (
    <Card
      className={cn(
        "relative h-full gap-6 p-6",
        tier.highlighted && "ring-2 ring-primary",
      )}
    >
      {tier.highlighted ? (
        <Badge className="absolute top-6 right-6">Most popular</Badge>
      ) : null}
      <CardHeader className="gap-2 px-0">
        <CardTitle className="text-lg">{tier.name}</CardTitle>
        <CardDescription>{tier.tagline}</CardDescription>
        <div className="mt-3 flex items-baseline gap-1">
          <span className="font-heading text-4xl tracking-tight text-foreground">
            ${tier.price}
          </span>
          <span className="text-sm text-muted-foreground">
            /{tier.interval}
          </span>
        </div>
      </CardHeader>
      <Separator />
      <CardContent className="flex-1 px-0">
        <ul className="flex flex-col gap-3">
          {tier.features.map((feature) => (
            <PricingFeature key={feature}>{feature}</PricingFeature>
          ))}
        </ul>
      </CardContent>
      <Button
        asChild
        variant={tier.highlighted ? "default" : "outline"}
        className="h-11 w-full rounded-lg text-base"
      >
        <a href={WAITLIST_URL} target="_blank" rel="noopener noreferrer">
          {tier.cta}
        </a>
      </Button>
    </Card>
  );
}
