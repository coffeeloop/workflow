// Console guard, installed by the workflow plugin. Every e2e spec imports `test` and `expect` from this file,
// never `test` from '@playwright/test' (guard_diff.py and the ready check refuse that).
//
// A test fails on any browser console.error, uncaught page error, or script/worker/wasm served as HTML (a
// bundler that didn't emit the file). The messages print in full, so nobody has to guess "the known warning".
//
// This file is locked while a ticket is building. To expect errors in ONE test (a scenario about failure
// handling), the test opts in: test.use({ expectConsole: [/overpass/i] }). Project-wide exceptions go in
// .claude/verify-harness.yaml `console_allow` through /ticket with the user's approval (run_verb.py passes
// them in as WF_CONSOLE_ALLOW), never here.
import { test as base, expect } from '@playwright/test';

const projectAllow = (process.env.WF_CONSOLE_ALLOW ?? '')
  .split('\n')
  .filter(Boolean)
  .map((s) => new RegExp(s));

export const test = base.extend<{ expectConsole: RegExp[]; consoleGuard: void }>({
  expectConsole: [[], { option: true }],
  consoleGuard: [
    async ({ page, expectConsole }, use, testInfo) => {
      const errors: string[] = [];
      const allowed = [...projectAllow, ...expectConsole];
      const add = (s: string) => {
        if (!allowed.some((r) => r.test(s))) errors.push(s);
      };
      page.on('console', (m) => {
        if (m.type() === 'error') add(`console.error: ${m.text()} (${m.location().url || 'inline'})`);
      });
      page.on('pageerror', (e) => add(`pageerror: ${e.message}`));
      page.on('response', (r) => {
        const ct = r.headers()['content-type'] ?? '';
        if (/\.(m?js|wasm)(\?|$)/.test(r.url()) && ct.includes('text/html')) add(`script served as HTML: ${r.url()}`);
      });
      await use();
      for (const e of errors) console.log(`CONSOLE ${testInfo.title}: ${e}`);
      expect(errors, 'browser errors during the test (fix the cause; see console-guard.ts)').toEqual([]);
    },
    { auto: true },
  ],
});

export { expect };
