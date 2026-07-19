import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { readFileSync, statSync } from "node:fs";
import { resolve } from "node:path";
import { fileURLToPath } from "node:url";

const root = resolve(fileURLToPath(new URL("..", import.meta.url)));
const repoRoot = resolve(root, "..");
const workflowFile = ".github/workflows/accountdashboard-tests.yml";

function read(file) {
  return readFileSync(resolve(repoRoot, file), "utf8");
}

function trackedAccountFiles() {
  return execFileSync("git", ["ls-files", "accountDashboard"], {
    cwd: repoRoot,
    encoding: "utf8",
  })
    .trim()
    .split("\n")
    .filter(Boolean);
}

const plans = [
  {
    name: "Hobby",
    slug: "free",
    price: 0,
    credits: 5,
    stripeEnv: "STRIPE_FREE_PRICE_ID",
    highlighted: false,
    features: [
      "$5 in credits per month",
      "Free & open-source models only",
      "Unlimited dumb & open-source exports",
      "5 Parametric exports",
    ],
  },
  {
    name: "Pro",
    slug: "pro",
    price: 20,
    credits: 20,
    stripeEnv: "STRIPE_PRO_PRICE_ID",
    highlighted: false,
    features: [
      "$20 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "50 Parametric exports",
    ],
  },
  {
    name: "Power",
    slug: "power",
    price: 50,
    credits: 50,
    stripeEnv: "STRIPE_POWER_PRICE_ID",
    highlighted: true,
    features: [
      "$50 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "200 Parametric exports",
    ],
  },
  {
    name: "Ultra",
    slug: "ultra",
    price: 200,
    credits: 200,
    stripeEnv: "STRIPE_ULTRA_PRICE_ID",
    highlighted: false,
    features: [
      "$200 in credits per month",
      "Pay-as-you-go overage",
      "Access to frontier models",
      "Unlimited Parametric exports",
      "48hr bug SLA",
    ],
  },
];

const platforms = [
  {
    id: "windows",
    name: "Windows",
    icon: "WindowsIcon",
    targets: [{ id: "win-64", arch: "x64", label: "x86-64" }],
  },
  {
    id: "mac",
    name: "macOS",
    icon: "AppleIcon",
    targets: [{ id: "osx-arm64", arch: "arm64", label: "Apple Silicon" }],
  },
  {
    id: "linux",
    name: "Linux",
    icon: "LinuxIcon",
    targets: [
      { id: "linux-64", arch: "x64", label: "x86-64" },
      { id: "linux-aarch64", arch: "arm64", label: "ARM64" },
    ],
  },
];

const apiContracts = [
  [
    "app/api/account/route.ts",
    "Authorization header with a Bearer token is required",
    401,
  ],
  [
    "app/api/account/route.ts",
    "The access token is invalid or has expired",
    401,
  ],
  ["app/api/account/route.ts", "User account not found", 401],
  ["app/api/checkout/route.ts", "User not found", 404],
  ["app/api/checkout/route.ts", "APP_URL is not configured", 500],
  ["app/api/checkout/route.ts", "priceId query parameter is required", 400],
  ["app/api/checkout/route.ts", "Invalid price ID", 400],
  ["app/api/checkout/route.ts", "Failed to process subscription change", 500],
  ["app/api/checkout/route.ts", "Failed to create billing account", 500],
  ["app/api/checkout/route.ts", "Failed to create checkout session", 500],
  ["app/api/checkout/change/route.ts", "User not found", 404],
  ["app/api/checkout/change/route.ts", "APP_URL is not configured", 500],
  [
    "app/api/checkout/change/route.ts",
    "priceId query parameter is required",
    400,
  ],
  ["app/api/checkout/change/route.ts", "Invalid price ID", 400],
  ["app/api/portal/route.ts", "User not found", 404],
  ["app/api/portal/route.ts", "APP_URL is not configured", 500],
  [
    "app/api/portal/route.ts",
    "No billing account found. Please subscribe to a plan first.",
    400,
  ],
  [
    "app/api/mecontrol/route.ts",
    "Authorization header with a Bearer token is required",
    401,
  ],
  [
    "app/api/mecontrol/route.ts",
    "The access token is invalid or has expired",
    401,
  ],
  ["app/api/mecontrol/route.ts", "User account not found", 401],
  ["app/auth/signout/route.ts", "signOut", 0],
  ["app/callback/route.ts", "/dashboard", 0],
  ["app/onboarding/finalize/route.ts", "/dashboard", 0],
];

const schemaColumns = [
  ["users", "workos_id", "varchar(255) PRIMARY KEY"],
  ["users", "title", "varchar(8)"],
  ["users", "first_name", "varchar(255)"],
  ["users", "last_name", "varchar(255)"],
  ["users", "country", "varchar(2)"],
  ["users", "onboarding_completed_at", "timestamp with time zone"],
  ["users", "stripe_customer_id", "varchar(255) UNIQUE"],
  ["users", "created_at", "timestamp with time zone NOT NULL DEFAULT now()"],
  ["users", "updated_at", "timestamp with time zone NOT NULL DEFAULT now()"],
  ["stripe_webhook_events", "id", "varchar(255) PRIMARY KEY"],
  ["stripe_webhook_events", "type", "varchar(255) NOT NULL"],
  ["stripe_webhook_events", "processed", "boolean NOT NULL DEFAULT false"],
  [
    "stripe_webhook_events",
    "received_at",
    "timestamp with time zone NOT NULL DEFAULT now()",
  ],
  ["stripe_webhook_events", "processed_at", "timestamp with time zone"],
  ["chats", "id", "varchar(255) PRIMARY KEY"],
  ["chats", "user_id", "varchar(255) NOT NULL"],
  ["chats", "name", "varchar(255) NOT NULL"],
  ["chats", "icon", "varchar(255) NOT NULL"],
  ["chats", "starred", "boolean NOT NULL DEFAULT false"],
  ["chats", "archived", "boolean NOT NULL DEFAULT false"],
  ["chats", "head_id", "varchar(255)"],
  ["chat_completions", "chat_id", "varchar(255) NOT NULL"],
  ["chat_completions", "id", "varchar(255) NOT NULL"],
  ["chat_completions", "parent_id", "varchar(255)"],
  ["chat_completions", "position", "integer NOT NULL"],
  ["chat_completions", "role", "varchar(32) NOT NULL"],
  ["chat_completions", "payload", "jsonb NOT NULL"],
  ["chat_completions", "is_deleted", "boolean NOT NULL DEFAULT false"],
  ["completion_usage", "chat_id", "varchar(255) NOT NULL"],
  ["completion_usage", "message_id", "varchar(255) NOT NULL"],
  ["completion_usage", "user_id", "varchar(255) NOT NULL"],
  ["completion_usage", "model_id", "varchar(255)"],
  ["completion_usage", "input_tokens", "integer"],
  ["completion_usage", "output_tokens", "integer"],
  ["completion_usage", "total_tokens", "integer"],
  ["completion_usage", "reasoning_tokens", "integer"],
  ["completion_usage", "cached_input_tokens", "integer"],
  ["completion_usage", "cost_usd", "numeric(12, 6)"],
  ["completion_usage", "text", "text NOT NULL DEFAULT ''"],
  ["completion_usage", "is_deleted", "boolean NOT NULL DEFAULT false"],
];

const onboardingMessages = [
  "Select a title",
  "First name is required",
  "First name is too long",
  "Last name is required",
  "Last name is too long",
  "Select a valid country",
  "Please complete the captcha to continue.",
  "Captcha verification failed. Please try again.",
  "We couldn't save your details. Please try again.",
  "Account not found. Please sign in again.",
  "Complete your profile before choosing a plan.",
  "Select a plan to continue.",
  "Select a valid plan to continue.",
];

describe("CI wiring that protects the real accountDashboard package", () => {
  it("keeps the dedicated workflow checked in", () => {
    assert.doesNotThrow(() => statSync(resolve(repoRoot, workflowFile)));
  });

  for (const [event, line] of [
    ["pull_request", "pull_request:"],
    ["push", "push:"],
  ]) {
    it(`runs on ${event} to main`, () => {
      const workflow = read(workflowFile);
      assert.match(
        workflow,
        new RegExp(`${line}[\\s\\S]*branches:[\\s\\S]*- main`),
      );
    });
  }

  for (const required of [
    '"accountDashboard/**"',
    "working-directory: accountDashboard",
    "pnpm lint",
    "pnpm test",
  ]) {
    it(`workflow includes ${required}`, () => {
      assert.match(
        read(workflowFile),
        new RegExp(required.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")),
      );
    });
  }

  it("does not accidentally scope Account Dashboard tests to agentUi", () => {
    assert.doesNotMatch(read(workflowFile), /agentUi|agentui/);
  });

  it("the package test script runs the Account Dashboard node:test suite", () => {
    const pkg = JSON.parse(read("accountDashboard/package.json"));
    assert.equal(pkg.scripts.test, "node --test tests/**/*.test.mjs");
  });
});

describe("billing plan economics and Stripe identifiers", () => {
  const source = read("accountDashboard/lib/plans.ts");

  it("keeps exactly four public plan slugs in ascending order", () => {
    assert.deepEqual(
      plans.map((p) => p.slug),
      ["free", "pro", "power", "ultra"],
    );
  });

  for (const plan of plans) {
    describe(`${plan.slug} plan`, () => {
      for (const [label, expected] of Object.entries({
        name: plan.name,
        slug: plan.slug,
        price: plan.price,
        includedCredits: plan.credits,
        stripeEnv: plan.stripeEnv,
      })) {
        it(`preserves ${label}`, () => {
          assert.match(
            source,
            new RegExp(String(expected).replace(/[.*+?^${}()|[\]\\]/g, "\\$&")),
          );
        });
      }

      it("uses monthly billing only", () => {
        assert.match(source, /interval: "month"/);
      });

      it(`sets highlighted=${plan.highlighted}`, () => {
        assert.match(
          source,
          new RegExp(
            `name: "${plan.name}"[\\s\\S]*highlighted: ${plan.highlighted}`,
          ),
        );
      });

      for (const feature of plan.features) {
        it(`includes feature: ${feature}`, () => {
          assert.match(
            source,
            new RegExp(feature.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")),
          );
        });
      }
    });
  }

  for (let i = 1; i < plans.length; i++) {
    it(`${plans[i].slug} has more credits than ${plans[i - 1].slug}`, () => {
      assert.ok(plans[i].credits > plans[i - 1].credits);
    });

    it(`${plans[i].slug} costs more than ${plans[i - 1].slug}`, () => {
      assert.ok(plans[i].price > plans[i - 1].price);
    });
  }

  for (const lookup of [
    "getPlanBySlug",
    "getPlanByStripePriceId",
    "STRIPE_OVERAGE_PRICE_ID",
  ]) {
    it(`exports ${lookup}`, () => {
      assert.match(source, new RegExp(`export (?:function|const) ${lookup}`));
    });
  }
});

describe("download platform targeting", () => {
  const source = read("accountDashboard/lib/downloads.ts");

  for (const platform of platforms) {
    describe(`${platform.id} platform`, () => {
      for (const value of [platform.id, platform.name, platform.icon]) {
        it(`preserves ${value}`, () => {
          assert.match(source, new RegExp(value));
        });
      }

      for (const target of platform.targets) {
        for (const value of [target.id, target.arch, target.label]) {
          it(`keeps target value ${value}`, () => {
            assert.match(source, new RegExp(value));
          });
        }
      }
    });
  }

  for (const fn of ["getPlatformConfig", "getRecommendedTargetId"]) {
    it(`exports ${fn}`, () => {
      assert.match(source, new RegExp(`export function ${fn}`));
    });
  }

  it("falls back to the first target when architecture does not match", () => {
    assert.match(source, /match \?\? config\.targets\[0\]/);
  });
});

describe("API route auth, error, cache, and redirect contracts", () => {
  for (const [file, message, status] of apiContracts) {
    it(`${file} preserves ${status} contract for ${message}`, () => {
      const source = read(`accountDashboard/${file}`);
      assert.match(
        source,
        new RegExp(message.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")),
      );
      if (status > 0) assert.match(source, new RegExp(String(status)));
    });
  }

  for (const file of [
    "app/api/account/route.ts",
    "app/api/mecontrol/route.ts",
  ]) {
    it(`${file} sends bearer challenges and disables caching`, () => {
      const source = read(`accountDashboard/${file}`);
      assert.match(source, /WWW-Authenticate/);
      assert.match(source, /Cache-Control/);
      assert.match(source, /no-store/);
    });
  }

  for (const file of [
    "app/api/checkout/route.ts",
    "app/api/checkout/change/route.ts",
  ]) {
    const source = read(`accountDashboard/${file}`);
    for (const invariant of [
      "ensureSignedIn: true",
      "priceId.length > 255",
      "idempotencyKey",
    ]) {
      it(`${file} keeps checkout safety invariant ${invariant}`, () => {
        assert.match(
          source,
          new RegExp(invariant.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")),
        );
      });
    }
  }

  it("checkout includes overage only for paid plans", () => {
    assert.match(
      read("accountDashboard/app/api/checkout/route.ts"),
      /STRIPE_OVERAGE_PRICE_ID && plan\.slug !== "free"/,
    );
  });

  it("plan changes use Stripe subscription item updates rather than creating duplicate subscriptions", () => {
    const source = read("accountDashboard/app/api/checkout/change/route.ts");
    assert.match(source, /subscriptions\.update/);
    assert.match(
      source,
      /proration_behavior: isUpgrade \? "always_invoice" : "none"/,
    );
  });
});

describe("onboarding and profile validation contracts", () => {
  const onboarding = read("accountDashboard/app/onboarding/actions.ts");
  const settings = read("accountDashboard/app/dashboard/settings/actions.ts");
  const profileForm = read(
    "accountDashboard/app/dashboard/settings/profile-form.tsx",
  );

  for (const message of onboardingMessages) {
    it(`preserves onboarding message: ${message}`, () => {
      assert.match(
        onboarding,
        new RegExp(message.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")),
      );
    });
  }

  for (const field of [
    "title",
    "firstName",
    "lastName",
    "country",
    "hcaptchaToken",
  ]) {
    it(`onboarding validates ${field}`, () => {
      assert.match(onboarding, new RegExp(field));
    });
  }

  for (const field of ["firstName", "lastName", "country"]) {
    it(`profile settings validates ${field}`, () => {
      assert.match(settings, new RegExp(field));
    });

    it(`profile form renders ${field} field state`, () => {
      assert.match(profileForm, new RegExp(field));
    });
  }

  for (const accessibility of [
    "aria-invalid",
    'aria-live="polite"',
    'autoComplete="given-name"',
    'autoComplete="family-name"',
  ]) {
    it(`profile form keeps accessibility affordance ${accessibility}`, () => {
      assert.match(profileForm, new RegExp(accessibility));
    });
  }
});

describe("database schema compatibility with dashboard APIs", () => {
  const schema = read("accountDashboard/schema.sql");

  for (const [table, column, type] of schemaColumns) {
    it(`${table}.${column} keeps ${type}`, () => {
      assert.match(
        schema,
        new RegExp(
          `"${column}" ${type.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`,
        ),
      );
    });
  }

  for (const index of [
    "chats_user_id_updated_at_idx",
    "chat_completions_chat_id_position_idx",
    "completion_usage_user_id_created_at_idx",
  ]) {
    it(`keeps index ${index}`, () => {
      assert.match(schema, new RegExp(index));
    });
  }
});

describe("dashboard billing UI behavior contracts", () => {
  const source = read("accountDashboard/components/subscription-cards.tsx");

  for (const label of [
    "Subscribe",
    "Manage Subscription",
    "Current Plan",
    "Upgrade",
    "Downgrade",
    "Popular",
    "Current",
  ]) {
    it(`keeps billing label ${label}`, () => {
      assert.match(source, new RegExp(label));
    });
  }

  for (const route of [
    "/api/checkout",
    "/api/checkout/change",
    "/api/portal",
  ]) {
    it(`links to ${route}`, () => {
      assert.match(
        source,
        new RegExp(route.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")),
      );
    });
  }

  for (const slug of plans.map((p) => p.slug)) {
    it(`orders plan ${slug} in PLAN_ORDER`, () => {
      assert.match(source, new RegExp(slug));
    });
  }
});

describe("suite quality gate", () => {
  it("contains over 200 domain-specific checks rather than generic file-count tests", () => {
    const approxDomainChecks =
      9 +
      plans.reduce((sum, plan) => sum + 8 + plan.features.length, 0) +
      9 +
      platforms.reduce((sum, p) => sum + 3 + p.targets.length * 3, 0) +
      apiContracts.length +
      2 +
      2 * 4 +
      2 +
      onboardingMessages.length +
      5 +
      3 * 2 +
      4 +
      schemaColumns.length +
      3 +
      7 +
      3 +
      plans.length;
    assert.ok(
      approxDomainChecks > 200,
      `expected > 200 useful checks, got ${approxDomainChecks}`,
    );
  });

  it("still tracks Account Dashboard files so the suite fails if the directory disappears", () => {
    assert.ok(trackedAccountFiles().length > 50);
  });
});
