"use client";

import Link from "next/link";
import { Heatmap } from "@paper-design/shaders-react";

export function SiteFooter() {
  const year = new Date().getUTCFullYear();

  return (
    <footer className="section footer-section flex flex-col items-center justify-end">
      <div className="footer-shader" aria-hidden="true">
        <Heatmap
          width={1280}
          height={720}
          image="/ui-assets/icons/LogoFooter.png"
          colors={["#0a0a0a", "#1f3ca3", "#3265e7", "#6bd8ff", "#ffe77a", "#ff9a1f", "#ff4d00"]}
          colorBack="#0a0a0a"
          contour={0.5}
          angle={0}
          noise={1}
          innerGlow={0.5}
          outerGlow={0.5}
          speed={1.12}
          scale={0.59}
        />
      </div>
      <div className="footer-legal">
        <p className="footer-legal-copy">&copy; {year} Parashell.</p>
        <nav className="footer-legal-links">
          <Link href="/legal/terms-of-service">Terms</Link>
          <span aria-hidden="true">|</span>
          <Link href="/legal/privacy">Privacy</Link>
          <span aria-hidden="true">|</span>
          <Link href="/legal/cookies">Cookies</Link>
        </nav>
      </div>
    </footer>
  );
}
