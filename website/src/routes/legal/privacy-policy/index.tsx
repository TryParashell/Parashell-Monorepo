import "../../brand/index.css";
import "./index.css";
import { Title, Meta } from "@solidjs/meta";
import { marked } from "marked";
import { Header } from "~/component/header";
import { Footer } from "~/component/footer";
import { Legal } from "~/component/legal";
import { LocaleLinks } from "~/component/locale-links";
import content from "./content.md?raw";

const html = marked.parse(content, { async: false, gfm: true }) as string;

export default function PrivacyPolicy() {
  return (
    <main data-page="legal">
      <Title>Parashell :: Privacy Policy</Title>
      <LocaleLinks path="/legal/privacy-policy" />
      <Meta name="description" content="Parashell privacy policy" />
      <div data-component="container">
        <Header />

        <div data-component="content">
          <section data-component="brand-content">
            <article data-component="privacy-policy" innerHTML={html} />
          </section>
        </div>
        <Footer />
      </div>
      <Legal />
    </main>
  );
}
