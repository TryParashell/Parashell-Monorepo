import "./index.css";
import { Title, Meta } from "@solidjs/meta";
import { For, Show } from "solid-js";
import { Header } from "~/component/header";
import { Footer } from "~/component/footer";
import { Legal } from "~/component/legal";
import { useI18n } from "~/context/i18n";
import { LocaleLinks } from "~/component/locale-links";
import { config } from "~/config";
import type { Key } from "~/i18n";

type Plan = {
  slug: string;
  name: Key;
  tagline: Key;
  price: number;
  features: Key[];
  highlighted: boolean;
};

const plans: Plan[] = [
  {
    slug: "free",
    name: "pricing.plan.hobby.name",
    tagline: "pricing.plan.hobby.tagline",
    price: 0,
    features: [
      "pricing.plan.hobby.feature1",
      "pricing.plan.hobby.feature2",
      "pricing.plan.hobby.feature3",
    ],
    highlighted: false,
  },
  {
    slug: "pro",
    name: "pricing.plan.pro.name",
    tagline: "pricing.plan.pro.tagline",
    price: 20,
    features: [
      "pricing.plan.pro.feature1",
      "pricing.plan.pro.feature2",
      "pricing.plan.pro.feature3",
    ],
    highlighted: false,
  },
  {
    slug: "power",
    name: "pricing.plan.power.name",
    tagline: "pricing.plan.power.tagline",
    price: 50,
    features: [
      "pricing.plan.power.feature1",
      "pricing.plan.power.feature2",
      "pricing.plan.power.feature3",
    ],
    highlighted: true,
  },
  {
    slug: "ultra",
    name: "pricing.plan.ultra.name",
    tagline: "pricing.plan.ultra.tagline",
    price: 200,
    features: [
      "pricing.plan.ultra.feature1",
      "pricing.plan.ultra.feature2",
      "pricing.plan.ultra.feature3",
    ],
    highlighted: false,
  },
];

export default function Pricing() {
  const i18n = useI18n();

  return (
    <main data-page="pricing">
      <Title>{i18n.t("pricing.title")}</Title>
      <LocaleLinks path="/pricing" />
      <Meta name="description" content={i18n.t("pricing.meta.description")} />
      <div data-component="container">
        <Header />

        <div data-component="content">
          <section data-component="pricing-hero">
            <h1>{i18n.t("pricing.hero.title")}</h1>
            <p>{i18n.t("pricing.hero.subtitle")}</p>
          </section>

          <section data-component="pricing-plans">
            <ul data-slot="plans">
              <For each={plans}>
                {(plan) => (
                  <li
                    data-slot="plan"
                    data-highlighted={plan.highlighted ? "" : undefined}
                  >
                    <Show when={plan.highlighted}>
                      <span data-slot="badge">
                        {i18n.t("pricing.mostPopular")}
                      </span>
                    </Show>

                    <div data-slot="plan-head">
                      <h2>{i18n.t(plan.name)}</h2>
                      <p data-slot="tagline">{i18n.t(plan.tagline)}</p>
                    </div>

                    <div data-slot="price">
                      <Show
                        when={plan.price > 0}
                        fallback={<strong>{i18n.t("pricing.free")}</strong>}
                      >
                        <strong>${plan.price}</strong>
                        <span>{i18n.t("pricing.perMonth")}</span>
                      </Show>
                    </div>

                    <a
                      href={config.dashboardUrl}
                      data-slot="cta-button"
                      data-highlighted={plan.highlighted ? "" : undefined}
                    >
                      {i18n.t(
                        plan.price > 0 ? "pricing.cta" : "pricing.cta.free",
                      )}
                    </a>

                    <ul data-slot="features">
                      <For each={plan.features}>
                        {(feature) => (
                          <li>
                            <span aria-hidden="true">[*]</span>
                            <span>{i18n.t(feature)}</span>
                          </li>
                        )}
                      </For>
                    </ul>
                  </li>
                )}
              </For>
            </ul>
          </section>
        </div>
        <Footer />
      </div>
      <Legal />
    </main>
  );
}
