"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  Settings,
  CreditCard,
  Download,
  LogOut,
  ChevronsUpDown,
  MessagesSquare,
} from "lucide-react";
import { ProfileAvatar } from "@/components/profile-avatar";
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuItem,
} from "@/components/ui/dropdown-menu";

const navMain = [
  { title: "Overview", href: "/dashboard", icon: LayoutDashboard },
  {
    title: "Completions",
    href: "/dashboard/completions",
    icon: MessagesSquare,
  },
  { title: "Billing", href: "/dashboard/billing", icon: CreditCard },
  { title: "Settings", href: "/dashboard/settings", icon: Settings },
];

const navSecondary = [
  {
    title: "Downloads",
    href: "https://www.parashell.cloud/download",
    icon: Download,
    external: true,
  },
];

function NavItem({
  item,
  isActive,
}: {
  item: {
    title: string;
    href: string;
    icon: React.ComponentType<{ className?: string }>;
    external?: boolean;
  };
  isActive: boolean;
}) {
  const Icon = item.icon;
  const className = `group flex h-[30px] w-full min-w-0 items-center gap-2 rounded-md px-2.5 text-left text-sm cursor-pointer transition-colors ${
    isActive
      ? "bg-accent text-accent-foreground font-medium"
      : "text-foreground hover:bg-accent hover:text-accent-foreground"
  }`;
  const content = (
    <>
      <span className="flex h-4 w-4 shrink-0 items-center justify-center text-muted-foreground">
        <Icon className="size-3.5" />
      </span>
      <span className="min-w-0 truncate">{item.title}</span>
    </>
  );
  return (
    <div>
      {item.external ? (
        <a href={item.href} title={item.title} className={className}>
          {content}
        </a>
      ) : (
        <Link href={item.href} title={item.title} className={className}>
          {content}
        </Link>
      )}
    </div>
  );
}

export function AppSidebar({
  firstName,
  lastName,
  email,
  profilePictureUrl,
}: {
  firstName: string;
  lastName: string;
  email: string;
  profilePictureUrl?: string;
}) {
  const pathname = usePathname();
  const initials =
    `${firstName.charAt(0)}${lastName.charAt(0)}`.toUpperCase() || "?";

  return (
    <div className="flex flex-col gap-2">
      <div className="flex flex-col gap-3.5 border-0 px-0">
        <div className="flex min-h-8 w-full items-center gap-2 px-2 py-2">
          <DropdownMenu>
            <DropdownMenuTrigger className="flex w-full min-w-0 items-center gap-2 rounded-md outline-none cursor-pointer focus-visible:ring-2 focus-visible:ring-ring">
              <ProfileAvatar
                email={email}
                profilePictureUrl={profilePictureUrl}
                name={`${firstName} ${lastName}`.trim()}
                initials={initials}
                className="size-7 shrink-0"
                fallbackClassName="text-xs"
              />
              <div className="flex min-w-0 flex-1 flex-col items-start">
                <span className="w-full truncate text-left text-sm font-medium text-primary">
                  {firstName} {lastName}
                </span>
                <span className="w-full truncate text-left text-xs text-muted-foreground">
                  {email}
                </span>
              </div>
              <ChevronsUpDown className="ml-auto size-4 shrink-0 text-muted-foreground" />
            </DropdownMenuTrigger>
            <DropdownMenuContent
              side="bottom"
              align="start"
              sideOffset={8}
              className="w-56"
            >
              <DropdownMenuGroup>
                <DropdownMenuLabel>
                  <div className="flex flex-col">
                    <span>
                      {firstName} {lastName}
                    </span>
                    <span className="font-normal text-muted-foreground">
                      {email}
                    </span>
                  </div>
                </DropdownMenuLabel>
              </DropdownMenuGroup>
              <DropdownMenuSeparator />
              <DropdownMenuItem
                className="cursor-pointer"
                onClick={() => {
                  const form = document.getElementById(
                    "signout-form",
                  ) as HTMLFormElement;
                  form?.requestSubmit();
                }}
              >
                <LogOut className="mr-2 size-4" />
                Sign out
              </DropdownMenuItem>
            </DropdownMenuContent>
          </DropdownMenu>
          <form
            id="signout-form"
            action="/auth/signout"
            method="POST"
            className="hidden"
          />
        </div>
      </div>
      <nav className="flex flex-col gap-px">
        <div className="flex flex-col gap-px">
          {navMain.map((item) => (
            <NavItem
              key={item.href}
              item={item}
              isActive={pathname === item.href}
            />
          ))}
        </div>
        <div className="shrink-0 py-1.5 px-2.5" aria-hidden="true">
          <div className="border-t border-border" />
        </div>
        <div className="flex flex-col gap-px">
          {navSecondary.map((item) => (
            <NavItem
              key={item.href}
              item={item}
              isActive={pathname === item.href}
            />
          ))}
        </div>
      </nav>
    </div>
  );
}
