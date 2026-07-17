import { useLanguage } from "~/context/language";
import { useI18n } from "~/context/i18n";

export function Footer() {
  const language = useLanguage();
  const i18n = useI18n();

  return (
    <footer data-component="footer">
      <div data-slot="cell">
        <a href={language.route("/download")}>{i18n.t("nav.free")}</a>
      </div>
      <div data-slot="cell">
        <a href={language.route("/pricing")}>{i18n.t("footer.pricing")}</a>
      </div>
      <div data-slot="cell">
        <a href="https://docs.parashell.cloud">{i18n.t("nav.docs")}</a>
      </div>
      <div data-slot="cell">
        <a href={language.route("/contact")}>{i18n.t("nav.contact")}</a>
      </div>
    </footer>
  );
}
