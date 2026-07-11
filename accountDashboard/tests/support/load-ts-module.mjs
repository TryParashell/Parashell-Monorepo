import assert from 'node:assert/strict';
import { createRequire } from 'node:module';
import { readFileSync } from 'node:fs';
import { dirname, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import ts from 'typescript';

const nativeRequire = createRequire(import.meta.url);
const repoRoot = resolve(fileURLToPath(new URL('../../..', import.meta.url)));
const moduleCache = new Map();

function defaultMocks(request) {
  if (request === '@/components/icons/windows-icon') {
    return { WindowsIcon: function WindowsIcon() {} };
  }
  if (request === '@/components/icons/apple-icon') {
    return { AppleIcon: function AppleIcon() {} };
  }
  if (request === '@/components/icons/linux-icon') {
    return { LinuxIcon: function LinuxIcon() {} };
  }
  return undefined;
}

export function loadTsModule(relativePath, mocks = {}) {
  const absolutePath = resolve(repoRoot, relativePath);
  if (moduleCache.has(absolutePath)) {
    return moduleCache.get(absolutePath).exports;
  }

  const source = readFileSync(absolutePath, 'utf8');
  const { outputText, diagnostics } = ts.transpileModule(source, {
    compilerOptions: {
      module: ts.ModuleKind.CommonJS,
      target: ts.ScriptTarget.ES2022,
      esModuleInterop: true,
      jsx: ts.JsxEmit.ReactJSX,
    },
    fileName: absolutePath,
    reportDiagnostics: true,
  });

  const blockingDiagnostics = diagnostics?.filter((diagnostic) => diagnostic.category === ts.DiagnosticCategory.Error) ?? [];
  assert.deepEqual(blockingDiagnostics, [], `TypeScript transpile errors while loading ${relativePath}`);

  const loadedModule = { exports: {} };
  moduleCache.set(absolutePath, loadedModule);

  function localRequire(request) {
    if (Object.hasOwn(mocks, request)) {
      return mocks[request];
    }
    const defaultMock = defaultMocks(request);
    if (defaultMock !== undefined) {
      return defaultMock;
    }
    if (request.startsWith('@/')) {
      return loadTsModule(`accountDashboard/${request.slice(2)}.ts`, mocks);
    }
    if (request.startsWith('./') || request.startsWith('../')) {
      return loadTsModule(resolve(dirname(relativePath), request), mocks);
    }
    return nativeRequire(request);
  }

  const fn = new Function('exports', 'require', 'module', '__filename', '__dirname', outputText);
  fn(loadedModule.exports, localRequire, loadedModule, absolutePath, dirname(absolutePath));
  return loadedModule.exports;
}
