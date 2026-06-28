import { UserCircleIcon } from "@phosphor-icons/react";

import {
  Empty,
  EmptyHeader,
  EmptyMedia,
  EmptyTitle,
  EmptyDescription,
} from "@/components/ui/empty";

export function SignedOutView() {
  return (
    <div className="flex h-svh items-center justify-center bg-background p-6">
      <Empty className="border-none">
        <EmptyHeader>
          <EmptyMedia variant="icon">
            <UserCircleIcon size={24} />
          </EmptyMedia>
          <EmptyTitle>Sign in to Parashell</EmptyTitle>
          <EmptyDescription>
            Use the Parashell account button in FreeCAD to sign in, then the
            Agent will be ready to use.
          </EmptyDescription>
        </EmptyHeader>
      </Empty>
    </div>
  );
}
