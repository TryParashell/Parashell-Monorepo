import "./index.css";
import { Meta, Title } from "@solidjs/meta";
import { createSignal, type JSX, onMount, Show } from "solid-js";
import { Footer } from "~/component/footer";
import { Header } from "~/component/header";
import { Legal } from "~/component/legal";
import { LocaleLinks } from "~/component/locale-links";
import { useI18n } from "~/context/i18n";
import { useLanguage } from "~/context/language";
import type { DownloadPlatform } from "./types";

interface LatestRelease {
  available: boolean;
  version?: string;
  tag?: string;
  htmlUrl?: string;
  publishedAt?: string | null;
  downloads?: Record<DownloadPlatform, string | null>;
}

type OS = "macOS" | "Windows" | "Linux" | null;

function detectOS(): OS {
  if (typeof navigator === "undefined") return null;
  const platform = navigator.platform.toLowerCase();
  const userAgent = navigator.userAgent.toLowerCase();

  if (platform.includes("mac") || userAgent.includes("mac")) return "macOS";
  if (platform.includes("win") || userAgent.includes("win")) return "Windows";
  if (platform.includes("linux") || userAgent.includes("linux")) return "Linux";
  return null;
}

function getDownloadPlatform(os: OS): DownloadPlatform {
  switch (os) {
    case "macOS":
      return "darwin-aarch64";
    case "Windows":
      return "windows-x64";
    case "Linux":
      return "linux-x64";
    default:
      return "darwin-aarch64";
  }
}

function getDownloadHref(
  platform: DownloadPlatform,
  channel: "stable" | "beta" = "stable",
) {
  return `/download/${channel}/${platform}`;
}

function IconDownload(props: JSX.SvgSVGAttributes<SVGSVGElement>) {
  return (
    <svg
      width="20"
      height="20"
      viewBox="0 0 20 20"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        d="M13.9583 10.6247L10 14.583L6.04167 10.6247M10 2.08301V13.958M16.25 17.9163H3.75"
        stroke="currentColor"
        stroke-width="1.5"
        stroke-linecap="square"
      />
    </svg>
  );
}

function IconApple(props: JSX.SvgSVGAttributes<SVGSVGElement>) {
  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        d="M20.0035 7.15814C19.3171 7.5784 18.7485 8.16594 18.351 8.86579C17.9534 9.56563 17.74 10.3549 17.7305 11.1597C17.7332 12.0655 18.0016 12.9506 18.5024 13.7054C19.0032 14.4602 19.7144 15.0515 20.5479 15.4061C20.2193 16.4664 19.7329 17.4712 19.1051 18.3868C18.2069 19.6798 17.2677 20.9727 15.8387 20.9727C14.4096 20.9727 14.0421 20.1425 12.3952 20.1425C10.7892 20.1425 10.2175 21 8.91088 21C7.60426 21 6.69246 19.8022 5.6444 18.3323C4.25999 16.2732 3.49913 13.8583 3.45312 11.3774C3.45312 7.29427 6.10722 5.13028 8.72032 5.13028C10.1086 5.13028 11.2656 6.04208 12.1366 6.04208C12.9669 6.04208 14.2599 5.07572 15.8387 5.07572C16.6504 5.05478 17.4548 5.23375 18.1811 5.59689C18.9074 5.96003 19.5332 6.49619 20.0035 7.15814ZM15.0901 3.34726C15.7861 2.52858 16.18 1.49589 16.2062 0.421702C16.2074 0.280092 16.1937 0.13875 16.1654 0C14.9699 0.116777 13.8644 0.686551 13.0757 1.59245C12.3731 2.37851 11.9643 3.38362 11.9188 4.43697C11.9193 4.56507 11.933 4.69278 11.9597 4.81808C12.0539 4.8359 12.1496 4.84503 12.2455 4.84536C12.7964 4.80152 13.3327 4.64611 13.8217 4.38858C14.3108 4.13104 14.7423 3.77676 15.0901 3.34726Z"
        fill="currentColor"
      />
    </svg>
  );
}

function IconWindows(props: JSX.SvgSVGAttributes<SVGSVGElement>) {
  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        d="M2 2H11.481V11.4769H2V2ZM12.519 2H22V11.4769H12.519V2ZM2 12.519H11.481V22H2V12.519ZM12.519 12.519H22V22H12.519"
        fill="currentColor"
      />
    </svg>
  );
}

function IconLinux(props: JSX.SvgSVGAttributes<SVGSVGElement>) {
  return (
    <svg
      width="24"
      height="24"
      viewBox="0 0 24 24"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      {...props}
    >
      <path
        d="M4.34591 22.7088C5.61167 22.86 7.03384 23.6799 8.22401 23.8247C9.42058 23.9758 9.79086 23.0098 9.79086 23.0098C9.79086 23.0098 11.1374 22.7088 12.553 22.6741C13.97 22.6344 15.3113 22.9688 15.3113 22.9688C15.3113 22.9688 15.5714 23.5646 16.057 23.8247C16.5426 24.0898 17.588 24.1257 18.258 23.4198C18.9293 22.7088 20.7204 21.8132 21.7261 21.2533C22.7382 20.6922 22.5525 19.8364 21.917 19.5763C21.2816 19.3163 20.7614 18.9063 20.8011 18.1196C20.8357 17.3394 20.24 16.8193 20.24 16.8193C20.24 16.8193 20.7614 15.1025 20.2759 13.6805C19.7903 12.2648 18.1889 9.98819 16.9577 8.27657C15.7266 6.55985 16.7719 4.5779 15.651 2.04503C14.5299 -0.491656 11.623 -0.341713 10.0562 0.739505C8.4893 1.8208 8.96968 4.50225 9.04526 5.77447C9.12084 7.04022 9.07985 7.94598 8.93509 8.27146C8.79033 8.60198 7.77951 9.80243 7.1082 10.8081C6.43818 11.819 5.95254 13.906 5.46187 14.7669C4.98142 15.6228 5.31711 16.403 5.31711 16.403C5.31711 16.403 4.98149 16.5182 4.71628 17.0795C4.45616 17.6342 3.93601 17.8993 2.99948 18.0801C2.06934 18.2709 2.06934 18.8705 2.29357 19.5419C2.51902 20.2119 2.29357 20.5873 2.03346 21.4431C1.77342 22.2988 3.07506 22.5588 4.34591 22.7088Z"
        fill="currentColor"
      />
    </svg>
  );
}

export default function Download() {
  const i18n = useI18n();
  const language = useLanguage();
  const [detectedOS, setDetectedOS] = createSignal<OS>(null);
  const [release, setRelease] = createSignal<LatestRelease | null>(null);
  const [loading, setLoading] = createSignal(true);

  onMount(() => {
    setDetectedOS(detectOS());
    fetch("/api/latest-release")
      .then((response) => (response.ok ? response.json() : null))
      .then((data: LatestRelease | null) => {
        if (data?.available) setRelease(data);
      })
      .catch(() => {})
      .finally(() => setLoading(false));
  });

  function hrefForPlatform(platform: DownloadPlatform) {
    const direct = release()?.downloads?.[platform];
    if (direct) return direct;
    return language.route(getDownloadHref(platform));
  }

  return (
    <main data-page="download">
      <Title>{i18n.t("download.title")}</Title>
      <LocaleLinks path="/download" />
      <Meta name="description" content={i18n.t("download.meta.description")} />
      <div data-component="container">
        <Header hideGetStarted />

        <div data-component="content">
          <section data-component="download-hero">
            <div data-component="hero-text">
              <h1>{i18n.t("download.hero.title")}</h1>
              <p>{i18n.t("download.meta.description")}</p>
              <Show
                when={!loading()}
                fallback={
                  <p
                    data-slot="version"
                    role="status"
                    aria-label={i18n.t("download.version.loading")}
                  >
                    <span
                      data-component="version-skeleton"
                      aria-hidden="true"
                    />
                  </p>
                }
              >
                <Show when={release()?.version}>
                  {(version) => (
                    <p data-slot="version">
                      {i18n.t("download.version", { version: version() })}
                    </p>
                  )}
                </Show>
              </Show>
              <Show when={detectedOS()}>
                <a
                  href={hrefForPlatform(getDownloadPlatform(detectedOS()))}
                  data-component="download-button"
                >
                  <IconDownload />
                  {i18n.t("download.hero.button", { os: detectedOS()! })}
                </a>
              </Show>
            </div>
          </section>

          <section data-component="download-section">
            <div data-component="section-label">
              <span>[1]</span> {i18n.t("download.section.desktop")}
            </div>
            <div data-component="section-content">
              <div data-component="download-row">
                <div data-component="download-info">
                  <span data-slot="icon">
                    <IconApple />
                  </span>
                  <span>{i18n.t("download.platform.macosAppleSilicon")}</span>
                </div>
                <a
                  href={hrefForPlatform("darwin-aarch64")}
                  data-component="action-button"
                >
                  {i18n.t("download.action.download")}
                </a>
              </div>
              <div data-component="download-row">
                <div data-component="download-info">
                  <span data-slot="icon">
                    <IconWindows />
                  </span>
                  <span>{i18n.t("download.platform.windowsX64")}</span>
                </div>
                <a
                  href={hrefForPlatform("windows-x64")}
                  data-component="action-button"
                >
                  {i18n.t("download.action.download")}
                </a>
              </div>
              <div data-component="download-row">
                <div data-component="download-info">
                  <span data-slot="icon">
                    <IconLinux />
                  </span>
                  <span>{i18n.t("download.platform.linuxDeb")}</span>
                </div>
                <a
                  href={hrefForPlatform("linux-x64")}
                  data-component="action-button"
                >
                  {i18n.t("download.action.download")}
                </a>
              </div>
              <div data-component="download-row">
                <div data-component="download-info">
                  <span data-slot="icon">
                    <IconLinux />
                  </span>
                  <span>{i18n.t("download.platform.linuxRpm")}</span>
                </div>
                <a
                  href={hrefForPlatform("linux-aarch64")}
                  data-component="action-button"
                >
                  {i18n.t("download.action.download")}
                </a>
              </div>
              <p data-slot="platform-note">
                {i18n.t("download.platform.note")}
              </p>
            </div>
          </section>
        </div>

        <Footer />
      </div>
      <Legal />
    </main>
  );
}
