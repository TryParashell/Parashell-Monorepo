"use client";

import * as React from "react";
import Link from "next/link";
import Spline from "@splinetool/react-spline";
import type { Application, SPEObject } from "@splinetool/runtime";
import { List, CaretRightIcon } from "@phosphor-icons/react";

import { cn } from "@/lib/utils";
import { EyeCatchButton } from "@/components/eye-catch-button";
import {
  NavigationMenu,
  NavigationMenuContent,
  NavigationMenuItem,
  NavigationMenuLink,
  NavigationMenuList,
  NavigationMenuTrigger,
  navigationMenuTriggerStyle,
} from "@/components/ui/navigation-menu";
import {
  Sheet,
  SheetClose,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";

const SPLINE_SCENE = "/ui-assets/spline/para_logo.spline";

const WAITLIST_URL = "https://waitlist.parashell.cloud";

const LOGO_OBJECT_NAME = "logo";
const ORBIT_DURATION = 2300;
const COLLAPSE_THRESHOLD = 24;
const POINTER_MAX_TILT = 16 * (Math.PI / 180);
const TILT_DAMPING = 0.08;

const DEG = Math.PI / 180;

type RotationKey = {
  t: number;
  x: number;
  y: number;
  z: number;
};

const ORBIT_KEYS: RotationKey[] = [
  { t: 0, x: 0, y: 0, z: 0 },
  { t: 0.3, x: 34 * DEG, y: -45 * DEG, z: 0 },
  { t: 0.58, x: 90 * DEG, y: 0, z: 0 },
  { t: 0.82, x: 0, y: 90 * DEG, z: 0 },
  { t: 1, x: 0, y: 0, z: 0 },
];

function easeInOutCubic(t: number) {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function sampleOrbit(progress: number) {
  let start = ORBIT_KEYS[0];
  let end = ORBIT_KEYS[ORBIT_KEYS.length - 1];

  for (let i = 0; i < ORBIT_KEYS.length - 1; i += 1) {
    if (progress >= ORBIT_KEYS[i].t && progress <= ORBIT_KEYS[i + 1].t) {
      start = ORBIT_KEYS[i];
      end = ORBIT_KEYS[i + 1];
      break;
    }
  }

  const span = end.t - start.t;
  const local = span === 0 ? 0 : (progress - start.t) / span;
  const eased = easeInOutCubic(local);

  return {
    x: start.x + (end.x - start.x) * eased,
    y: start.y + (end.y - start.y) * eased,
    z: start.z + (end.z - start.z) * eased,
  };
}

type NavLink = {
  title: string;
  href: string;
  description: string;
};

const productLinks: NavLink[] = [
  {
    title: "Agent",
    href: "/product/agent",
    description: "Autonomous design engineer",
  },
  {
    title: "Space",
    href: "/product/space",
    description: "For sub-second edits",
  },
  {
    title: "Cobalt",
    href: "/product/cobalt",
    description: "Parashell plays well with others",
  },
];

const resourceLinks: NavLink[] = [
  {
    title: "Documentation",
    href: "#docs",
    description: "Guides, API references, and tutorials to get started.",
  },
  {
    title: "Changelog",
    href: "#changelog",
    description: "See what shipped across the Parashell platform.",
  },
];

function MenuLink({ title, href, description }: NavLink) {
  return (
    <li>
      <NavigationMenuLink href={href}>
        <span className="text-sm font-medium leading-none text-foreground">
          {title}
        </span>
        <span className="line-clamp-2 text-sm leading-snug text-muted-foreground">
          {description}
        </span>
      </NavigationMenuLink>
    </li>
  );
}

export function SiteNavbar() {
  const [collapsed, setCollapsed] = React.useState(false);
  const [hovered, setHovered] = React.useState(false);
  const [menuOpen, setMenuOpen] = React.useState(false);

  const logoRef = React.useRef<SPEObject | null>(null);
  const baseRotationRef = React.useRef({ x: 0, y: 0, z: 0 });
  const pointerRef = React.useRef({ x: 0, y: 0 });
  const tiltRef = React.useRef({ x: 0, y: 0 });
  const orbitRef = React.useRef({ active: false, start: 0 });
  const frameRef = React.useRef<number | null>(null);

  React.useEffect(() => {
    const onScroll = () => {
      setCollapsed(window.scrollY > COLLAPSE_THRESHOLD);
    };

    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });

    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  React.useEffect(() => {
    const onMove = (event: PointerEvent) => {
      pointerRef.current.x = (event.clientX / window.innerWidth) * 2 - 1;
      pointerRef.current.y = (event.clientY / window.innerHeight) * 2 - 1;
    };

    window.addEventListener("pointermove", onMove, { passive: true });

    return () => window.removeEventListener("pointermove", onMove);
  }, []);

  React.useEffect(() => {
    const reduceMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;

    const tick = (now: number) => {
      const logo = logoRef.current;

      if (logo) {
        const base = baseRotationRef.current;

        if (orbitRef.current.active) {
          const progress = Math.min(
            1,
            (now - orbitRef.current.start) / ORBIT_DURATION,
          );
          const offset = sampleOrbit(progress);

          logo.rotation.x = base.x + offset.x;
          logo.rotation.y = base.y + offset.y;
          logo.rotation.z = base.z + offset.z;

          if (progress >= 1) {
            orbitRef.current.active = false;
          }
        } else if (!reduceMotion) {
          const targetX = -pointerRef.current.y * POINTER_MAX_TILT;
          const targetY = pointerRef.current.x * POINTER_MAX_TILT;
          const tilt = tiltRef.current;

          tilt.x += (targetX - tilt.x) * TILT_DAMPING;
          tilt.y += (targetY - tilt.y) * TILT_DAMPING;

          logo.rotation.x = base.x + tilt.x;
          logo.rotation.y = base.y + tilt.y;
          logo.rotation.z = base.z;
        }
      }

      frameRef.current = requestAnimationFrame(tick);
    };

    frameRef.current = requestAnimationFrame(tick);

    return () => {
      if (frameRef.current !== null) {
        cancelAnimationFrame(frameRef.current);
      }
    };
  }, []);

  const handleLoad = React.useCallback((app: Application) => {
    const logo = app.findObjectByName(LOGO_OBJECT_NAME);
    if (!logo) {
      return;
    }

    logoRef.current = logo;
    baseRotationRef.current = {
      x: logo.rotation.x,
      y: logo.rotation.y,
      z: logo.rotation.z,
    };
  }, []);

  const runOrbit = React.useCallback(() => {
    if (!logoRef.current || orbitRef.current.active) {
      return;
    }

    const reduceMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)",
    ).matches;
    if (reduceMotion) {
      return;
    }

    orbitRef.current = { active: true, start: performance.now() };
  }, []);

  return (
    <header
      className="navbar"
      data-collapsed={collapsed ? "true" : "false"}
      data-hovered={hovered ? "true" : "false"}
      onMouseEnter={() => setHovered(true)}
      onMouseLeave={() => setHovered(false)}
    >
      <div className="navbar-bar">
        <a
          href="#top"
          className="navbar-logo"
          aria-label="Parashell home"
          onMouseEnter={runOrbit}
          onFocus={runOrbit}
        >
          <span className="navbar-logo-canvas block">
            <Spline scene={SPLINE_SCENE} onLoad={handleLoad} />
          </span>
        </a>

        <nav className="navbar-nav navbar-desktop">
          <NavigationMenu>
            <NavigationMenuList>
              <NavigationMenuItem>
                <NavigationMenuTrigger className="navbar-menu-item">
                  Product
                </NavigationMenuTrigger>
                <NavigationMenuContent>
                  <ul className="grid w-72 gap-1 p-2">
                    {productLinks.map((link) => (
                      <MenuLink key={link.href} {...link} />
                    ))}
                  </ul>
                </NavigationMenuContent>
              </NavigationMenuItem>

              <NavigationMenuItem>
                <NavigationMenuTrigger className="navbar-menu-item">
                  Resources
                </NavigationMenuTrigger>
                <NavigationMenuContent>
                  <ul className="grid w-72 gap-1 p-2">
                    {resourceLinks.map((link) => (
                      <MenuLink key={link.href} {...link} />
                    ))}
                  </ul>
                </NavigationMenuContent>
              </NavigationMenuItem>

              <NavigationMenuItem>
                <NavigationMenuLink
                  asChild
                  className={cn(
                    navigationMenuTriggerStyle(),
                    "navbar-menu-item",
                  )}
                >
                  <Link href="/pricing">Pricing</Link>
                </NavigationMenuLink>
              </NavigationMenuItem>

              <NavigationMenuItem>
                <NavigationMenuLink
                  asChild
                  className={cn(
                    navigationMenuTriggerStyle(),
                    "navbar-menu-item",
                  )}
                >
                  <Link href="/enterprise">Enterprise</Link>
                </NavigationMenuLink>
              </NavigationMenuItem>

              <NavigationMenuItem>
                <EyeCatchButton
                  href={WAITLIST_URL}
                  icon={<CaretRightIcon weight="bold" />}
                  className="w-auto font-mono text-xs tracking-widest uppercase"
                >
                  Waitlist
                </EyeCatchButton>
              </NavigationMenuItem>
            </NavigationMenuList>
          </NavigationMenu>
        </nav>

        <div className="navbar-mobile">
          <Sheet open={menuOpen} onOpenChange={setMenuOpen}>
            <SheetTrigger className="navbar-menu-item navbar-menu-trigger">
              <List className="size-4" weight="bold" />
              Menu
            </SheetTrigger>
            <SheetContent side="right" className="navbar-drawer">
              <SheetHeader>
                <SheetTitle className="navbar-drawer-title">Menu</SheetTitle>
              </SheetHeader>
              <nav className="navbar-drawer-nav">
                <Accordion type="single" collapsible>
                  <AccordionItem value="product" className="navbar-drawer-item">
                    <AccordionTrigger className="navbar-drawer-trigger">
                      Product
                    </AccordionTrigger>
                    <AccordionContent>
                      <ul className="navbar-drawer-sublist">
                        {productLinks.map((link) => (
                          <li key={link.href}>
                            <SheetClose asChild>
                              <Link
                                href={link.href}
                                className="navbar-drawer-sublink"
                              >
                                <span className="navbar-drawer-sublink-title">
                                  {link.title}
                                </span>
                                <span className="navbar-drawer-sublink-desc">
                                  {link.description}
                                </span>
                              </Link>
                            </SheetClose>
                          </li>
                        ))}
                      </ul>
                    </AccordionContent>
                  </AccordionItem>

                  <AccordionItem
                    value="resources"
                    className="navbar-drawer-item"
                  >
                    <AccordionTrigger className="navbar-drawer-trigger">
                      Resources
                    </AccordionTrigger>
                    <AccordionContent>
                      <ul className="navbar-drawer-sublist">
                        {resourceLinks.map((link) => (
                          <li key={link.href}>
                            <SheetClose asChild>
                              <Link
                                href={link.href}
                                className="navbar-drawer-sublink"
                              >
                                <span className="navbar-drawer-sublink-title">
                                  {link.title}
                                </span>
                                <span className="navbar-drawer-sublink-desc">
                                  {link.description}
                                </span>
                              </Link>
                            </SheetClose>
                          </li>
                        ))}
                      </ul>
                    </AccordionContent>
                  </AccordionItem>
                </Accordion>

                <SheetClose asChild>
                  <Link href="/pricing" className="navbar-drawer-link">
                    Pricing
                  </Link>
                </SheetClose>
                <SheetClose asChild>
                  <Link href="/enterprise" className="navbar-drawer-link">
                    Enterprise
                  </Link>
                </SheetClose>

                <EyeCatchButton
                  href={WAITLIST_URL}
                  icon={<CaretRightIcon weight="bold" />}
                  className="font-mono text-xs tracking-widest uppercase"
                >
                  Waitlist
                </EyeCatchButton>
              </nav>
            </SheetContent>
          </Sheet>
        </div>
      </div>
    </header>
  );
}
