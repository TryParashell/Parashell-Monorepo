import "./index.css";
import mockup from "../asset/demo-1.avif";
import demoSpeedup from "../asset/demo-2.avif";
import demoParametric from "../asset/demo-3.avif";
import demoSuite from "../asset/demo-4.avif";
import { Title, Meta } from "@solidjs/meta";
import { A } from "@solidjs/router";
import { Header } from "~/component/header";
import { Footer } from "~/component/footer";
import { Legal } from "~/component/legal";
import { useI18n } from "~/context/i18n";
import { useLanguage } from "~/context/language";
import { LocaleLinks } from "~/component/locale-links";

export default function Home() {
  const i18n = useI18n();
  const language = useLanguage();

  return (
    <main data-page="home">
      <Title>{i18n.t("home.title")}</Title>
      <LocaleLinks path="/" />
      <Meta property="og:image" content="/social-share.png" />
      <Meta name="twitter:image" content="/social-share.png" />
      <div data-component="container">
        <Header />

        <div data-component="content">
          <section data-component="hero">
            <div data-slot="hero-copy">
              <h1>{i18n.t("home.hero.title")}</h1>
              <p>{i18n.t("home.hero.subtitle.a")}</p>
            </div>
            <div data-slot="hero-actions">
              <A href={language.route("/download")} data-slot="cta-button">
                <svg
                  width="18"
                  height="18"
                  viewBox="0 0 18 18"
                  fill="none"
                  xmlns="http://www.w3.org/2000/svg"
                  style="flex-shrink: 0;"
                >
                  <path
                    d="M12.1875 9.75L9.00001 12.9375L5.8125 9.75M9.00001 2.0625L9 12.375M14.4375 15.9375H3.5625"
                    stroke="currentColor"
                    stroke-width="1.5"
                    stroke-linecap="square"
                  />
                </svg>
                {i18n.t("nav.free")}
              </A>
              <A href={language.route("/contact")}>{i18n.t("nav.contact")}</A>
            </div>
          </section>

          <section data-component="mockup">
            <img src={mockup} alt={i18n.t("home.hero.title")} />
          </section>

          <section data-component="feature-demo">
            <div data-slot="section-title">
              <h3>{i18n.t("home.demo.speedup.title")}</h3>
              <p>{i18n.t("home.demo.speedup.body")}</p>
            </div>
            <img src={demoSpeedup} alt={i18n.t("home.demo.speedup.title")} />
          </section>

          <section data-component="feature-demo">
            <div data-slot="section-title">
              <h3>{i18n.t("home.demo.parametric.title")}</h3>
              <p>{i18n.t("home.demo.parametric.body")}</p>
            </div>
            <img
              src={demoParametric}
              alt={i18n.t("home.demo.parametric.title")}
            />
          </section>

          <section data-component="feature-demo">
            <div data-slot="section-title">
              <h3>{i18n.t("home.demo.suite.title")}</h3>
              <p>{i18n.t("home.demo.suite.body")}</p>
            </div>
            <img src={demoSuite} alt={i18n.t("home.demo.suite.title")} />
          </section>

          <section data-component="what">
            <div data-slot="section-title">
              <h3>{i18n.t("home.what.title")}</h3>
              <p>{i18n.t("home.what.body")}</p>
            </div>
            <ul>
              <li>
                <span>[*]</span>
                <div>
                  <strong>{i18n.t("home.what.lsp.title")}</strong>{" "}
                  {i18n.t("home.what.lsp.body")}
                </div>
              </li>
              <li>
                <span>[*]</span>
                <div>
                  <strong>{i18n.t("home.what.multiSession.title")}</strong>{" "}
                  {i18n.t("home.what.multiSession.body")}
                </div>
              </li>
              <li>
                <span>[*]</span>
                <div>
                  <strong>{i18n.t("home.what.anyModel.title")}</strong>{" "}
                  {i18n.t("home.what.anyModel.body")}
                </div>
              </li>
              <li>
                <span>[*]</span>
                <div>
                  <strong>{i18n.t("home.what.anyEditor.title")}</strong>{" "}
                  {i18n.t("home.what.anyEditor.body")}
                </div>
              </li>
              <li>
                <span>[*]</span>
                <div>
                  <strong>{i18n.t("home.what.parametric.title")}</strong>{" "}
                  {i18n.t("home.what.parametric.body")}
                </div>
              </li>
            </ul>
            <A href={language.route("/contact")}>
              <span>{i18n.t("home.what.readContact")} </span>
              <svg
                width="24"
                height="24"
                viewBox="0 0 24 24"
                fill="none"
                xmlns="http://www.w3.org/2000/svg"
              >
                <path
                  d="M6.5 12L17 12M13 16.5L17.5 12L13 7.5"
                  stroke="currentColor"
                  stroke-width="1.5"
                  stroke-linecap="square"
                />
              </svg>
            </A>
          </section>
        </div>
        <Footer />
      </div>
      <Legal />
    </main>
  );
}
