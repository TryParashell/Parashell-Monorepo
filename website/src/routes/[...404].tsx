import "./[...404].css";
import { Title } from "@solidjs/meta";
import { HttpStatusCode } from "@solidjs/start";
import logoLight from "../asset/parashell-logo-light.svg";
import logoDark from "../asset/parashell-logo-dark.svg";
import { useI18n } from "~/context/i18n";
import { useLanguage } from "~/context/language";

export default function NotFound() {
  const i18n = useI18n();
  const language = useLanguage();
  return (
    <main data-page="not-found">
      <Title>{i18n.t("notFound.title")}</Title>
      <HttpStatusCode code={404} />
      <div data-component="content">
        <section data-component="masthead">
          <a href={language.route("/")} data-slot="logo-link">
            <img
              data-slot="logo light"
              src={logoLight}
              alt={i18n.t("notFound.logoLightAlt")}
              width="1584"
              height="381"
            />
            <img
              data-slot="logo dark"
              src={logoDark}
              alt={i18n.t("notFound.logoDarkAlt")}
              width="1584"
              height="381"
            />
          </a>
          <h1 data-slot="title">{i18n.t("notFound.heading")}</h1>
        </section>

        <section data-component="actions">
          <div data-slot="action">
            <a href={language.route("/")}>{i18n.t("notFound.home")}</a>
          </div>
          <div data-slot="action">
            <a href={language.route("/contact")}>{i18n.t("nav.contact")}</a>
          </div>
          <div data-slot="action">
            <a href={language.route("/download")}>{i18n.t("nav.free")}</a>
          </div>
        </section>
      </div>
    </main>
  );
}
