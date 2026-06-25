export type PricingInterval = "month";

export type PricingTier = {
  name: string;
  slug: string;
  price: number;
  interval: PricingInterval;
  includedCredits: number;
  tagline: string;
  features: string[];
  stripePriceId: string;
  highlighted: boolean;
  cta: string;
};

export const pricingTiers: PricingTier[] = [
  {
    name: "Hobby",
    slug: "free",
    price: 0,
    interval: "month",
    includedCredits: 5,
    tagline: "Kick the tires on AI-driven CAD, free forever.",
    features: [
      "$5 in credits per month",
      "Free & open-source models only",
      "Unlimited dumb & open-source exports",
      "5 Parametric exports",
    ],
    stripePriceId: process.env.STRIPE_FREE_PRICE_ID ?? "",
    highlighted: false,
    cta: "Start for free",
  },
  {
    name: "Pro",
    slug: "pro",
    price: 20,
    interval: "month",
    includedCredits: 20,
    tagline: "Frontier models for serious side projects.",
    features: [
      "$20 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "50 Parametric exports",
    ],
    stripePriceId: process.env.STRIPE_PRO_PRICE_ID ?? "",
    highlighted: false,
    cta: "Get Pro",
  },
  {
    name: "Power",
    slug: "power",
    price: 50,
    interval: "month",
    includedCredits: 50,
    tagline: "The sweet spot for full-time builders shipping real assemblies.",
    features: [
      "$50 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "200 Parametric exports",
    ],
    stripePriceId: process.env.STRIPE_POWER_PRICE_ID ?? "",
    highlighted: true,
    cta: "Get Power",
  },
  {
    name: "Ultra",
    slug: "ultra",
    price: 200,
    interval: "month",
    includedCredits: 200,
    tagline: "Maximum throughput for teams who live in CAD.",
    features: [
      "$200 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "Unlimited Parametric exports",
      "48hr bug SLA",
    ],
    stripePriceId: process.env.STRIPE_ULTRA_PRICE_ID ?? "",
    highlighted: false,
    cta: "Get Ultra",
  },
];
