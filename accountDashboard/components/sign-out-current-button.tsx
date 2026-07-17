import { LogOut } from "lucide-react";
import { Button } from "@/components/ui/button";

export function SignOutCurrentButton() {
  return (
    <form action="/auth/signout" method="POST">
      <Button type="submit" variant="outline">
        <LogOut className="mr-2 size-4" />
        Sign out
      </Button>
    </form>
  );
}
