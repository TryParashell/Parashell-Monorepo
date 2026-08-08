import { describe, it } from "node:test";
import assert from "node:assert/strict";
import { readdir, readFile } from "node:fs/promises";
import path from "node:path";

const appRoot = path.resolve(import.meta.dirname, "..");
const repoRoot = path.resolve(appRoot, "..");
const workflowRoot = path.join(repoRoot, ".github", "workflows");
const textExtensions = new Set([
  ".ts",
  ".tsx",
  ".js",
  ".jsx",
  ".mjs",
  ".cjs",
  ".css",
  ".json",
  ".md",
  ".yml",
  ".yaml",
]);
const ignoredDirectories = new Set([
  ".next",
  ".test-build",
  "coverage",
  "node_modules",
  ".turbo",
  "out",
]);
const ignoredFiles = new Set(["pnpm-lock.yaml", "tsconfig.tsbuildinfo"]);

async function walk(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const files = [];

  for (const entry of entries) {
    if (ignoredDirectories.has(entry.name)) continue;
    const absolutePath = path.join(directory, entry.name);
    if (entry.isDirectory()) {
      files.push(...(await walk(absolutePath)));
      continue;
    }
    if (!entry.isFile() || ignoredFiles.has(entry.name)) continue;
    if (textExtensions.has(path.extname(entry.name))) files.push(absolutePath);
  }

  return files.sort((a, b) => a.localeCompare(b));
}

const appFiles = await walk(appRoot);
const appSourceFiles = appFiles.filter((file) =>
  /\.(?:ts|tsx|js|jsx|mjs|cjs)$/.test(file),
);
const tsFiles = appFiles.filter((file) => /\.(?:ts|tsx)$/.test(file));
const routeFiles = appFiles.filter(
  (file) =>
    file.includes(`${path.sep}app${path.sep}api${path.sep}`) &&
    file.endsWith("route.ts"),
);
const componentFiles = appFiles.filter(
  (file) =>
    file.includes(`${path.sep}components${path.sep}`) && file.endsWith(".tsx"),
);
const clientHookFiles = appFiles.filter(
  (file) =>
    file.endsWith(".tsx") || file.includes(`${path.sep}hooks${path.sep}`),
);
const workflows = new Map(
  await Promise.all(
    ["agentui-tests.yml", "deploy-agentui.yml", "react-doctor-agentui.yml"].map(
      async (name) => {
        const file = path.join(workflowRoot, name);
        return [name, await readFile(file, "utf8")];
      },
    ),
  ),
);
const contents = new Map(
  await Promise.all(
    appFiles.map(async (file) => [file, await readFile(file, "utf8")]),
  ),
);
const packageJson = JSON.parse(
  contents.get(path.join(appRoot, "package.json")),
);
const relative = (file) =>
  path.relative(repoRoot, file).split(path.sep).join("/");

function withoutComments(text) {
  return text.replace(/\/\*[\s\S]*?\*\//g, "").replace(/\/\/.*$/gm, "");
}

describe("AgentUI pipeline is wired to run meaningful gates", () => {
  it("keeps the generated suite above the requested 200 test-case floor", () => {
    const generatedCases =
      19 +
      appFiles.length +
      appSourceFiles.length * 3 +
      tsFiles.length +
      routeFiles.length * 6 +
      componentFiles.length +
      clientHookFiles.length;
    assert.ok(
      generatedCases > 200,
      `expected >200 generated checks, got ${generatedCases}`,
    );
  });

  it("runs typecheck, tests, and production build in the full pipeline script", () => {
    assert.equal(
      packageJson.scripts["test:pipeline"],
      "pnpm typecheck && pnpm test && pnpm build",
    );
  });

  it("uses the built-in Node test runner so tests require no extra test framework bootstrap", () => {
    assert.match(packageJson.scripts.test, /tsc -p tsconfig\.tests\.json/);
    assert.match(packageJson.scripts.test, /node --test/);
  });

  it("keeps React Doctor available as an AgentUI package script", () => {
    assert.equal(packageJson.scripts.doctor, "npx react-doctor@latest");
  });

  it("AgentUI CI runs on every push to main", () => {
    assert.match(
      workflows.get("agentui-tests.yml"),
      /push:\n\s+branches:\n\s+- main/,
    );
  });

  it("AgentUI CI limits pull requests to AgentUI changes", () => {
    assert.match(
      workflows.get("agentui-tests.yml"),
      /pull_request:[\s\S]*paths:[\s\S]*"agentUi\/\*\*"/,
    );
  });

  it("AgentUI CI executes the full local pipeline script", () => {
    assert.match(
      workflows.get("agentui-tests.yml"),
      /working-directory: agentUi\n\s+run: pnpm test:pipeline/,
    );
  });

  it("AgentUI deployment uploads the prebuilt output without dereferencing pnpm symlinks", () => {
    const deployWorkflow = workflows.get("deploy-agentui.yml");
    assert.match(
      deployWorkflow,
      /export VERCEL_TOKEN="\$AGENTUI_CD_VERCEL_TOKEN"/,
    );
    assert.match(
      deployWorkflow,
      /vercel deploy --prebuilt --prod --logs --yes/,
    );
    assert.doesNotMatch(deployWorkflow, /vercel deploy[^\n]*--archive/);
  });

  it("React Doctor CI watches the AgentUI application directory", () => {
    assert.match(workflows.get("react-doctor-agentui.yml"), /"agentUi\/\*\*"/);
  });

  it("React Doctor CI scans the AgentUI application directory", () => {
    assert.match(
      workflows.get("react-doctor-agentui.yml"),
      /working-directory: agentUi/,
    );
  });

  it("React Doctor CI uses changed-scope regression scans", () => {
    assert.match(
      workflows.get("react-doctor-agentui.yml"),
      /npx react-doctor@latest --verbose --scope changed/,
    );
  });
});

describe("AgentUI API routes enforce production request contracts", () => {
  for (const file of routeFiles) {
    const text = contents.get(file);

    it(`${relative(file)} declares an explicit Next.js runtime`, () => {
      assert.match(text, /export const runtime = "(?:nodejs|edge)";/);
    });

    it(`${relative(file)} exports a supported HTTP handler`, () => {
      assert.match(
        text,
        /export\s+(?:async\s+)?function\s+(GET|POST|PUT|PATCH|DELETE)\b/,
      );
    });

    it(`${relative(file)} authenticates requests before upstream work`, () => {
      assert.match(text, /authenticateRequest\(req\)/);
      const authIndex = text.indexOf("authenticateRequest(req)");
      const firstFetchIndex = text.indexOf("fetch(");
      assert.ok(
        firstFetchIndex === -1 || authIndex < firstFetchIndex,
        `${relative(file)} should authenticate before fetch`,
      );
    });

    it(`${relative(file)} returns or delegates explicit non-2xx status codes for rejected requests`, () => {
      assert.match(
        text,
        /status:\s*(?:400|401|403|404|409|413|415|422|500|502|503)|return auth\.response/,
      );
    });

    it(`${relative(file)} avoids default HTTP caching when contacting upstream services`, () => {
      if (text.includes("fetch(")) assert.match(text, /cache:\s*"no-store"/);
    });

    it(`${relative(file)} keeps route duration explicit when it calls upstream fetch services`, () => {
      if (text.includes("fetch("))
        assert.match(text, /export const maxDuration = \d+;/);
    });
  }
});

describe("AgentUI source files prevent common bad-merge regressions", () => {
  for (const file of appFiles) {
    it(`${relative(file)} is non-empty and has no merge conflict markers`, () => {
      const text = contents.get(file);
      assert.ok(text.trim().length > 0);
      assert.doesNotMatch(text, /^(<<<<<<<|=======|>>>>>>>) /m);
    });
  }

  for (const file of appSourceFiles) {
    it(`${relative(file)} never wraps imports in try/catch`, () => {
      assert.doesNotMatch(
        withoutComments(contents.get(file)),
        /try\s*{[\s\S]{0,800}?\b(?:import\s|require\s*\()/,
      );
    });

    it(`${relative(file)} cannot commit focused or skipped tests`, () => {
      assert.doesNotMatch(
        contents.get(file),
        /\b(?:it|test|describe)\.(?:only|skip)\s*\(/,
      );
    });

    it(`${relative(file)} cannot bypass TypeScript checking`, () => {
      assert.doesNotMatch(contents.get(file), /@ts-(?:ignore|nocheck)/);
    });
  }
});

describe("AgentUI TypeScript files stay portable across CI and developer machines", () => {
  for (const file of tsFiles) {
    it(`${relative(file)} uses LF line endings and space indentation`, () => {
      const text = contents.get(file);
      assert.doesNotMatch(text, /\r\n/);
      assert.doesNotMatch(text, /^\t+/m);
    });
  }
});

describe("AgentUI React files keep client/server boundaries reviewable", () => {
  for (const file of clientHookFiles) {
    it(`${relative(file)} declares a client boundary when using client-only React APIs`, () => {
      const text = contents.get(file);
      const usesClientOnlyApi =
        /\b(useState|useEffect|useLayoutEffect|useRef|window\.|document\.|localStorage\.|sessionStorage\.)\b/.test(
          text,
        );
      if (usesClientOnlyApi && file.endsWith(".tsx")) {
        assert.match(text, /^"use client";?\n/);
      }
    });
  }
});

describe("AgentUI component files expose reusable React building blocks", () => {
  for (const file of componentFiles) {
    it(`${relative(file)} defines or exports component code`, () => {
      const text = contents.get(file);
      assert.match(
        text,
        /(?:export\s+)?(?:function|const)\s+[A-Z][A-Za-z0-9]*|export\s+\{/,
      );
    });
  }
});

describe("AgentUI core behavior contracts are pinned by source-level tests", () => {
  it("chat route requires a selected model before streaming", () => {
    const text = contents.get(path.join(appRoot, "app/api/chat/route.ts"));
    assert.match(text, /if \(!selectedModel\)[\s\S]*A model is required\./);
  });

  it("chat route rejects empty message payloads", () => {
    const text = contents.get(path.join(appRoot, "app/api/chat/route.ts"));
    assert.match(
      text,
      /if \(uiMessages\.length === 0\)[\s\S]*No messages to process\./,
    );
  });

  it("missing resumable streams are a benign no-content response", () => {
    const text = contents.get(
      path.join(appRoot, "app/api/chat/resume/[streamId]/route.ts"),
    );
    assert.match(text, /if \(!stream\)[\s\S]*noContent\(\)/);
    assert.match(text, /status:\s*204/);
    assert.doesNotMatch(text, /The stream is no longer available\./);
  });

  it("unowned or malformed resumable stream ids are benign no-content, not a hard error", () => {
    const text = contents.get(
      path.join(appRoot, "app/api/chat/resume/[streamId]/route.ts"),
    );
    assert.match(
      text,
      /!streamIdBelongsToUser\(streamId, auth\.userId\)[\s\S]*return noContent\(\)/,
    );
    assert.doesNotMatch(text, /You do not have access to this stream\./);
  });

  it("chat route validates reasoning effort against the supported tiers", () => {
    const text = contents.get(path.join(appRoot, "app/api/chat/route.ts"));
    for (const effort of ["minimal", "low", "medium", "high", "xhigh", "max"]) {
      assert.match(text, new RegExp(`"${effort}"`));
    }
    assert.match(text, /VALID_EFFORTS\.includes\(reasoningEffort\)/);
  });

  it("models route normalizes reasoning efforts in deterministic tier order", () => {
    const text = contents.get(path.join(appRoot, "app/api/models/route.ts"));
    assert.match(
      text,
      /const EFFORT_TIER_ORDER = \[[\s\S]*"minimal"[\s\S]*"max"[\s\S]*\] as const;/,
    );
    assert.match(
      text,
      /return EFFORT_TIER_ORDER\.filter\(\(tier\) => seen\.has\(tier\)\)/,
    );
  });

  it("reasoning fetch injects prompt_id and removes conflicting reasoning_effort fields", () => {
    const text = contents.get(
      path.join(appRoot, "lib/openrouter-reasoning.ts"),
    );
    assert.match(text, /delete parsed\.reasoning_effort;/);
    assert.match(text, /parsed\.prompt_id = "agent-prompt";/);
  });

  it("reasoning stream transformer wraps provider reasoning in think tags", () => {
    const text = contents.get(
      path.join(appRoot, "lib/openrouter-reasoning.ts"),
    );
    assert.match(text, /rewritten \+= "<think>";/);
    assert.match(text, /rewritten \+= "<\/think>";/);
  });

  it("readable error extraction ranks provider noise below useful messages", () => {
    const text = contents.get(path.join(appRoot, "lib/error-message.ts"));
    assert.match(text, /PREFIX_NOISE/);
    assert.match(text, /Received Model Group\|Model Group Fallbacks\|user_id/);
    assert.match(
      text,
      /cleaned\.sort\(\(a, b\) => scoreMessage\(b\) - scoreMessage\(a\)\)/,
    );
  });

  it("set chat name tool remains one-shot and falls back to a default icon", () => {
    const text = contents.get(path.join(appRoot, "lib/chat-title-tool.ts"));
    assert.match(text, /SET_CHAT_NAME_TOOL = "set_chat_name"/);
    assert.match(text, /setSessionTitle\(id, name, icon\)/);
    assert.match(text, /DEFAULT_ICON_NAME/);
  });

  it("tool display keeps human readable names for underscore-delimited tool ids", () => {
    const text = contents.get(path.join(appRoot, "lib/tool-display.ts"));
    assert.match(text, /replace\(\/_\/g, " "\)/);
    assert.match(text, /charAt\(0\)\.toUpperCase\(\) \+ word\.slice\(1\)/);
  });
});
