"use client";

import { useRouter } from "next/navigation";
import { Gear } from "@phosphor-icons/react/dist/csr/Gear";
import { UserGear } from "@phosphor-icons/react/dist/csr/UserGear";

import { useAuthStore } from "@/lib/auth/auth-store";
import { manageAccount } from "@/lib/account-bridge";
import { UserAvatar } from "@/components/auth/user-avatar";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

export function UserMenu() {
  const session = useAuthStore((state) => state.session);
  const router = useRouter();

  if (!session) {
    return null;
  }

  return (
    <DropdownMenu>
      <DropdownMenuTrigger
        aria-label="Account menu"
        className="flex items-center rounded-full outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background data-[state=open]:ring-2 data-[state=open]:ring-ring"
      >
        <UserAvatar />
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="min-w-44">
        <DropdownMenuItem onSelect={() => router.push("/settings")}>
          <Gear weight="regular" />
          Settings
        </DropdownMenuItem>
        <DropdownMenuSeparator />
        <DropdownMenuItem onSelect={() => manageAccount()}>
          <UserGear weight="regular" />
          Manage account
        </DropdownMenuItem>
      </DropdownMenuContent>
    </DropdownMenu>
  );
}
