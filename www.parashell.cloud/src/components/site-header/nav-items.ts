export type NavLink = {
  title: string;
  href: string;
  description: string;
};

export const productItems: NavLink[] = [
  {
    title: "Agent",
    href: "/product/agent",
    description: "Autonomous AI that builds and edits full CAD assemblies",
  },
  {
    title: "Quick",
    href: "/product/quick",
    description: "Sub-second tweaks (COMING SOON)",
  },
  {
    title: "Cortex",
    href: "/product/cortex",
    description: "Keeping your models (and computer) safe",
  },
  {
    title: "Parametrics",
    href: "/product/parametrics",
    description: "Parashell plays well with others (COMING SOON)",
  },
  {
    title: "Open Source",
    href: "/open-source",
    description: "The core engine, free and open under LGPL",
  },
];
