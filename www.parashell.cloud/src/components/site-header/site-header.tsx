import { SiteLogo } from "@/components/site-header/site-logo";
import { MainNav } from "@/components/site-header/main-nav";
import { MobileNav } from "@/components/site-header/mobile-nav";

export function SiteHeader() {
  return (
    <header className="bg-background px-g2 fixed top-0 left-0 z-50 w-full border-b border-border">
      <div className="relative z-2 container grid h-[var(--site-header-height)] grid-cols-[1fr_auto_auto] items-center lg:grid-cols-[auto_1fr_auto]">
        <div className="justify-self-start">
          <SiteLogo />
        </div>
        <div className="justify-self-center">
          <MainNav />
        </div>
        <div className="justify-self-end">
          <MobileNav />
        </div>
      </div>
    </header>
  );
}
