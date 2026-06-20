import Link from "next/link";
import { NavigationMenuLink } from "@/components/ui/navigation-menu";
import type { NavLink } from "@/components/site-header/nav-items";

export function NavListItem({ title, href, description }: NavLink) {
  return (
    <li>
      <NavigationMenuLink asChild>
        <Link href={href} className="flex flex-col gap-1">
          <span className="text-sm font-medium text-foreground">{title}</span>
          <span className="line-clamp-2 text-sm leading-snug text-muted-foreground">
            {description}
          </span>
        </Link>
      </NavigationMenuLink>
    </li>
  );
}
