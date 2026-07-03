import {
  FeatureCard,
  type FeatureCardProps,
} from "@/components/home/feature-card";

const FEATURES: FeatureCardProps[] = [
  {
    title: "Lorem ipsum dolor sit amet",
    body: "Lorem ipsum dolor sit amet, consectetur adipiscing elit. Sed do eiusmod tempor incididunt ut labore et dolore magna aliqua. Ut enim ad minim veniam, quis nostrud exercitation ullamco laboris nisi ut aliquip ex ea commodo consequat.",
    imageSrc: "https://picsum.photos/seed/parashell-feature-1/960/540",
    imageAlt: "Abstract feature illustration",
    href: "/product/agent",
  },
  {
    title: "Consectetur adipiscing elit sed",
    body: "Duis aute irure dolor in reprehenderit in voluptate velit esse cillum dolore eu fugiat nulla pariatur. Excepteur sint occaecat cupidatat non proident, sunt in culpa qui officia deserunt mollit anim id est laborum.",
    imageSrc: "https://picsum.photos/seed/parashell-feature-2/960/540",
    imageAlt: "Abstract feature illustration",
    href: "/product/cortex",
    reverse: true,
  },
  {
    title: "Tempor incididunt ut labore",
    body: "Sed ut perspiciatis unde omnis iste natus error sit voluptatem accusantium doloremque laudantium, totam rem aperiam, eaque ipsa quae ab illo inventore veritatis et quasi architecto beatae vitae dicta sunt explicabo.",
    imageSrc: "https://picsum.photos/seed/parashell-feature-3/960/540",
    imageAlt: "Abstract feature illustration",
    href: "/product/parametrics",
  },
];

export function FeatureSection() {
  return (
    <section className="mt-20 flex flex-col gap-8">
      {FEATURES.map((feature) => (
        <FeatureCard key={feature.title} {...feature} />
      ))}
    </section>
  );
}
