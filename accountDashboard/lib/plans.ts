export type Plan = {
  name: string;
  slug: "free" | "pro" | "power" | "ultra";
  price: number;
  interval: "month";
  includedCredits: number;
  systemOverageCapUsd: number;
  features: string[];
  stripePriceId: string;
  highlighted: boolean;
};

export const OVERAGE_SOFT_CAP_THRESHOLDS = [0.75, 0.9, 1] as const;

export const STRIPE_OVERAGE_PRICE_ID =
  process.env.STRIPE_OVERAGE_PRICE_ID ?? "";

export const PLANS: Plan[] = [
  {
    name: "Hobby",
    slug: "free",
    price: 0,
    interval: "month",
    includedCredits: 5,
    systemOverageCapUsd: 0,
    features: [
      "$5 in credits per month",
      "Free & open-source models only",
      "Unlimited dumb & open-source exports",
      "5 Parametric exports",
    ],
    stripePriceId: process.env.STRIPE_FREE_PRICE_ID ?? "",
    highlighted: false,
  },
  {
    name: "Pro",
    slug: "pro",
    price: 20,
    interval: "month",
    includedCredits: 20,
    systemOverageCapUsd: 50,
    features: [
      "$20 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "50 Parametric exports",
    ],
    stripePriceId: process.env.STRIPE_PRO_PRICE_ID ?? "",
    highlighted: false,
  },
  {
    name: "Power",
    slug: "power",
    price: 50,
    interval: "month",
    includedCredits: 50,
    systemOverageCapUsd: 150,
    features: [
      "$50 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "200 Parametric exports",
    ],
    stripePriceId: process.env.STRIPE_POWER_PRICE_ID ?? "",
    highlighted: true,
  },
  {
    name: "Ultra",
    slug: "ultra",
    price: 200,
    interval: "month",
    includedCredits: 200,
    systemOverageCapUsd: 600,
    features: [
      "$200 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "Unlimited Parametric exports",
      "48hr bug SLA",
    ],
    stripePriceId: process.env.STRIPE_ULTRA_PRICE_ID ?? "",
    highlighted: false,
  },
];

export function getPlanBySlug(slug: string): Plan | undefined {
  if (!slug) return undefined;
  return PLANS.find((p) => p.slug === slug);
}

export function getPlanByStripePriceId(priceId: string): Plan | undefined {
  if (!priceId) return undefined;
  return PLANS.find((p) => p.stripePriceId && p.stripePriceId === priceId);
}

export function planAllowsOverages(slug: string): boolean {
  return slug !== "free";
}

export function getSystemOverageCapUsd(slug: string): number {
  const plan = getPlanBySlug(slug);
  return plan?.systemOverageCapUsd ?? 0;
}
