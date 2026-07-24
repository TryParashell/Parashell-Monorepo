import "./index.css";
import { Title, Meta } from "@solidjs/meta";
import { createSignal } from "solid-js";
import { Header } from "~/component/header";
import { Footer } from "~/component/footer";
import { Legal } from "~/component/legal";
import { Faq } from "~/component/faq";
import { useI18n } from "~/context/i18n";
import { LocaleLinks } from "~/component/locale-links";
import { config } from "~/config";

export default function Contact() {
  const i18n = useI18n();
  const [formData, setFormData] = createSignal({
    name: "",
    role: "",
    company: "",
    email: "",
    phone: "",
    alias: "",
    message: "",
  });
  const [isSubmitting, setIsSubmitting] = createSignal(false);
  const [showSuccess, setShowSuccess] = createSignal(false);
  const [error, setError] = createSignal("");

  const handleInputChange = (field: string) => (e: Event) => {
    const target = e.target as HTMLInputElement | HTMLTextAreaElement;
    setFormData((prev) => ({ ...prev, [field]: target.value }));
  };

  const handleSubmit = async (e: Event) => {
    e.preventDefault();
    setError("");
    setShowSuccess(false);
    setIsSubmitting(true);

    const data = formData();

    try {
      const response = await fetch(config.contactWebhookUrl, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          full_name: data.name,
          company_name: data.company,
          email: data.email,
          phone_number: data.phone,
          message: data.message,
        }),
      });

      if (response.ok) {
        setShowSuccess(true);
        setFormData({
          name: "",
          role: "",
          company: "",
          email: "",
          phone: "",
          alias: "",
          message: "",
        });
        setTimeout(() => setShowSuccess(false), 5000);
        return;
      }

      setError(i18n.t("enterprise.form.error.internalServer"));
    } catch (error) {
      console.error("Failed to submit form:", error);
      setError(i18n.t("enterprise.form.error.internalServer"));
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <main data-page="contact">
      <Title>{i18n.t("enterprise.title")}</Title>
      <LocaleLinks path="/contact" />
      <Meta
        name="description"
        content={i18n.t("enterprise.meta.description")}
      />
      <div data-component="container">
        <Header />

        <div data-component="content">
          <section data-component="contact-content">
            <div data-component="contact-columns">
              <div data-component="contact-column-1">
                <h1>{i18n.t("enterprise.hero.title")}</h1>
                <p>{i18n.t("enterprise.hero.body1")}</p>
                <p>{i18n.t("enterprise.hero.body2")}</p>
              </div>

              <div data-component="contact-column-2">
                <div data-component="contact-form">
                  <form onSubmit={handleSubmit}>
                    <div class="sr-only" aria-hidden="true">
                      <input
                        type="text"
                        name="alias"
                        tabIndex={-1}
                        autocomplete="new-password"
                        inputmode="none"
                        spellcheck={false}
                        value={formData().alias}
                        onInput={handleInputChange("alias")}
                      />
                    </div>

                    <div data-component="form-group">
                      <label for="name">
                        {i18n.t("enterprise.form.name.label")}
                      </label>
                      <input
                        id="name"
                        type="text"
                        required
                        value={formData().name}
                        onInput={handleInputChange("name")}
                        placeholder={i18n.t("enterprise.form.name.placeholder")}
                      />
                    </div>

                    <div data-component="form-group">
                      <label for="company">
                        {i18n.t("enterprise.form.company.label")}
                      </label>
                      <input
                        id="company"
                        type="text"
                        value={formData().company}
                        onInput={handleInputChange("company")}
                        placeholder={i18n.t(
                          "enterprise.form.company.placeholder",
                        )}
                      />
                    </div>

                    <div data-component="form-group">
                      <label for="email">
                        {i18n.t("enterprise.form.email.label")}
                      </label>
                      <input
                        id="email"
                        type="email"
                        required
                        value={formData().email}
                        onInput={handleInputChange("email")}
                        placeholder={i18n.t(
                          "enterprise.form.email.placeholder",
                        )}
                      />
                    </div>

                    <div data-component="form-group">
                      <label for="phone">
                        {i18n.t("enterprise.form.phone.label")}
                      </label>
                      <input
                        id="phone"
                        type="tel"
                        value={formData().phone}
                        onInput={handleInputChange("phone")}
                        placeholder={i18n.t(
                          "enterprise.form.phone.placeholder",
                        )}
                      />
                    </div>

                    <div data-component="form-group">
                      <label for="message">
                        {i18n.t("enterprise.form.message.label")}
                      </label>
                      <textarea
                        id="message"
                        required
                        rows={5}
                        value={formData().message}
                        onInput={handleInputChange("message")}
                        placeholder={i18n.t(
                          "enterprise.form.message.placeholder",
                        )}
                      />
                    </div>

                    <button
                      type="submit"
                      disabled={isSubmitting()}
                      data-slot="cta-button"
                    >
                      {isSubmitting()
                        ? i18n.t("enterprise.form.sending")
                        : i18n.t("enterprise.form.send")}
                    </button>
                  </form>

                  {showSuccess() && (
                    <div data-component="success-message">
                      {i18n.t("enterprise.form.success")}
                    </div>
                  )}
                  {error() && (
                    <div data-component="error-message">{error()}</div>
                  )}
                </div>
              </div>
            </div>
          </section>

          <section data-component="faq">
            <div data-slot="section-title">
              <h3>{i18n.t("enterprise.faq.title")}</h3>
            </div>
            <ul>
              <li>
                <Faq question={i18n.t("enterprise.faq.q1")}>
                  {i18n.t("enterprise.faq.a1")}
                </Faq>
              </li>
              <li>
                <Faq question={i18n.t("enterprise.faq.q2")}>
                  {i18n.t("enterprise.faq.a2")}
                </Faq>
              </li>
              <li>
                <Faq question={i18n.t("enterprise.faq.q3")}>
                  {i18n.t("enterprise.faq.a3")}
                </Faq>
              </li>
              <li>
                <Faq question={i18n.t("enterprise.faq.q4")}>
                  {i18n.t("enterprise.faq.a4")}
                </Faq>
              </li>
            </ul>
          </section>
        </div>
        <Footer />
      </div>
      <Legal />
    </main>
  );
}
