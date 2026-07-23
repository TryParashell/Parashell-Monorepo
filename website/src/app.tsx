import { MetaProvider, Title, Meta, Link } from "@solidjs/meta";
import { Router } from "@solidjs/router";
import { FileRoutes } from "@solidjs/start/router";
import { Suspense } from "solid-js";
import "@ibm/plex/css/ibm-plex.css";
import "./app.css";
import { LanguageProvider } from "~/context/language";
import { I18nProvider, useI18n } from "~/context/i18n";
import { Analytics } from "~/component/analytics";
import { strip } from "~/lib/language";

function AppMeta() {
  const i18n = useI18n();
  return (
    <>
      <Title>Parashell</Title>
      <Meta name="description" content={i18n.t("app.meta.description")} />
      <Link rel="icon" href="/favicon.ico" sizes="any" />
      <Link rel="icon" type="image/png" href="/favicon.png" />
      <Link rel="apple-touch-icon" href="/apple-touch-icon.png" />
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
