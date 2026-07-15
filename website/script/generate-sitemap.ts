#!/usr/bin/env bun
import { writeFile } from "fs/promises";
import { join, dirname } from "path";
import { fileURLToPath } from "url";
import { config } from "../src/config.js";
import { LOCALES, route } from "../src/lib/language.js";

const __dirname = dirname(fileURLToPath(import.meta.url));
const BASE_URL = config.baseUrl;
const PUBLIC_DIR = join(__dirname, "../public");

interface SitemapEntry {
  url: string;
  priority: number;
  changefreq: string;
}

function getMainRoutes(): SitemapEntry[] {
  const routes: SitemapEntry[] = [];

  const staticRoutes = [
    { path: "/", priority: 1.0, changefreq: "daily" },
    { path: "/download", priority: 0.9, changefreq: "weekly" },
    { path: "/contact", priority: 0.8, changefreq: "weekly" },
    { path: "/legal/privacy-policy", priority: 0.5, changefreq: "monthly" },
    { path: "/legal/terms-of-service", priority: 0.5, changefreq: "monthly" },
  ];

  for (const item of staticRoutes) {
    for (const locale of LOCALES) {
      routes.push({
        url: `${BASE_URL}${route(locale, item.path)}`,
        priority: item.priority,
        changefreq: item.changefreq,
      });
    }
  }

  return routes;
}

function generateSitemapXML(entries: SitemapEntry[]): string {
  const urls = entries
    .map(
      (entry) => `  <url>
    <loc>${entry.url}</loc>
    <changefreq>${entry.changefreq}</changefreq>
    <priority>${entry.priority}</priority>
  </url>`,
    )
    .join("\n");

  return `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls}
</urlset>`;
}

async function main() {
  console.log("Generating sitemap...");

  const mainRoutes = getMainRoutes();

  console.log(`Found ${mainRoutes.length} routes`);

  const xml = generateSitemapXML(mainRoutes);

  const outputPath = join(PUBLIC_DIR, "sitemap.xml");
  await writeFile(outputPath, xml, "utf-8");

  console.log(`Sitemap generated at ${outputPath}`);
}

void main();
