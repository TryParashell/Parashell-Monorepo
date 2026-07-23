import { MetaProvider, Title, Meta, Link } from "@solidjs/meta";
import { Router } from "@solidjs/router";
import { FileRoutes } from "@solidjs/start/router";
import { Suspense } from "solid-js";
import "@ibm/plex/css/ibm-plex.css";
import "./app.css";
import { LanguageProvider } from "~/context/language";
import { I18nProvider, useI18n } from "~/context/i18n";
import { Analytics } from "~/component/analytics";
import { VelocityScroll } from "~/component/velocity-scroll";
import { strip } from "~/lib/language";
import { config } from "~/config";

function AppMeta() {
  const i18n = useI18n();
  const socialImage = `${config.baseUrl}/social-share.png`;
  return (
    <>
      <Title>Parashell</Title>
      <Meta name="description" content={i18n.t("app.meta.description")} />
      <Link rel="icon" href="/favicon.ico" sizes="any" />
      <Link rel="icon" type="image/png" href="/favicon.png" />
      <Link rel="apple-touch-icon" href="/apple-touch-icon.png" />
      <Link rel="manifest" href="/site.webmanifest" />
      <Meta property="og:type" content="website" />
      <Meta property="og:site_name" content="Parashell" />
      <Meta property="og:title" content="Parashell" />
      <Meta
        property="og:description"
        content={i18n.t("app.meta.description")}
      />
      <Meta property="og:url" content={config.baseUrl} />
      <Meta property="og:image" content={socialImage} />
      <Meta property="og:image:width" content="1200" />
      <Meta property="og:image:height" content="630" />
      <Meta name="twitter:card" content="summary_large_image" />
      <Meta name="twitter:title" content="Parashell" />
      <Meta
        name="twitter:description"
        content={i18n.t("app.meta.description")}
      />
      <Meta name="twitter:image" content={socialImage} />
    </>
  );
}

export default function App() {
  return (
    <Router
      explicitLinks={true}
      transformUrl={strip}
      root={(props) => (
        <LanguageProvider>
          <I18nProvider>
            <MetaProvider>
              <AppMeta />
              <Analytics />
              <VelocityScroll />
              <Suspense>{props.children}</Suspense>
            </MetaProvider>
          </I18nProvider>
        </LanguageProvider>
      )}
    >
      <FileRoutes />
    </Router>
  );
}
