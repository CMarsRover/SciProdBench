import test from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import { build } from 'esbuild';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>');
Object.assign(globalThis, { window: dom.window, document: dom.window.document, Element: dom.window.Element });
const require = createRequire(import.meta.url);
const bundle = await build({
  entryPoints: [fileURLToPath(new URL('../src/utils/shareExport.ts', import.meta.url))],
  bundle: true, write: false, platform: 'node', format: 'esm', packages: 'external',
  plugins: [{ name: 'inline-style', setup(builder) {
    builder.onResolve({ filter: /\.css\?inline$/ }, () => ({ path: 'style', namespace: 'style' }));
    builder.onLoad({ filter: /.*/, namespace: 'style' }, () => ({ contents: 'export default ""' }));
    builder.onResolve({ filter: /^[^./]/ }, args => args.kind === 'entry-point' ? undefined : ({ path: pathToFileURL(require.resolve(args.path)).href, external: true }));
  } }],
});
const { generateShareHTML } = await import('data:text/javascript;base64,' + Buffer.from(bundle.outputFiles[0].text).toString('base64'));

test('shared worker report excludes raw context and active HTML', () => {
  const html = generateShareHTML({
    task: { task_description: 'test', status: 'completed' },
    trajectory: {
      final_answer: '<iframe src="https://bad.example"></iframe> [bad](javascript:alert(1))',
      summary: '', plan: [], context_tokens: 1,
      contexts: [{ agent: 'main', run_index: 0, messages: [{ role: 'system', blocks: [{ type: 'text', text: 'private-system-context' }] }] }],
      turns: [{ index: 1, agent: 'main', blocks: [], worker_runs: [{ worker_name: 'Research', run_index: 1, status: 'done', blocks: [{ type: 'text', text: 'worker finding' }], sub_plan_ids: [] }] }],
    },
  });
  const page = new JSDOM(html).window.document;
  assert.equal(page.querySelectorAll('script,iframe,object,embed,form').length, 0);
  assert.equal(page.querySelectorAll('a[href^="javascript:"]').length, 0);
  assert.equal(html.includes('private-system-context'), false);
  assert.equal(page.body.textContent?.includes('worker finding'), true);
  assert.ok(page.querySelector('meta[http-equiv="Content-Security-Policy"]'));
});
