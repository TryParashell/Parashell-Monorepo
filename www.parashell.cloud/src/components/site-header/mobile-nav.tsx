"use client";

import Link from "next/link";
import { MenuIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Sheet,
  SheetClose,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/components/ui/sheet";
import {
  productItems,
  resourcesItems,
} from "@/components/site-header/nav-items";

const primaryLinks = [
  { title: "Open Source", href: "/open-source" },
  { title: "Pricing", href: "/pricing" },
];

const sections = [
  { label: "Product", items: productItems },
  { label: "Resources", items: resourcesItems },
];

export function MobileNav() {
  return (
    <Sheet>
      <SheetTrigger asChild>
        <Button
          variant="ghost"
          size="icon"
          className="lg:hidden"
          aria-label="Open navigation menu"
        >
          <MenuIcon />
        </Button>
      </SheetTrigger>
      <SheetContent side="right" className="w-80">
        <SheetHeader>
          <SheetTitle>Menu</SheetTitle>
        </SheetHeader>
        <nav className="flex flex-col gap-6 overflow-y-auto px-4 pb-8">
          <div className="flex flex-col gap-1">
            {primaryLinks.map((link) => (
              <SheetClose key={link.href} asChild>
                <Link
                  href={link.href}
                  className="rounded-md px-2 py-2 text-sm font-medium text-foreground transition-colors hover:bg-muted"
                >
                  {link.title}
                </Link>
              </SheetClose>
            ))}
          </div>
          {sections.map((section) => (
            <div key={section.label} className="flex flex-col gap-2">
              <span className="px-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">
                {section.label}
              </span>
              <div className="flex flex-col gap-1">
                {section.items.map((item) => (
                  <SheetClose key={item.href} asChild>
                    <Link
                      href={item.href}
                      className="flex flex-col gap-0.5 rounded-md px-2 py-2 transition-colors hover:bg-muted"
                    >
                      <span className="text-sm font-medium text-foreground">
                        {item.title}
                      </span>
                      <span className="line-clamp-1 text-sm text-muted-foreground">
                        {item.description}
                      </span>
                    </Link>
                  </SheetClose>
                ))}
              </div>
            </div>
          ))}
        </nav>
      </SheetContent>
    </Sheet>
  );
}
