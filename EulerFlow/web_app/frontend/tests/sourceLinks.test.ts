import test from 'node:test';
import assert from 'node:assert/strict';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { createRequire } from 'node:module';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'esbuild';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>');
Object.assign(globalThis, { window: dom.window, document: dom.window.document, Element: dom.window.Element });
const require = createRequire(import.meta.url);
const bundle = await build({
  entryPoints: [fileURLToPath(new URL('../src/components/trajectory/SearchResults.tsx', import.meta.url))],
  bundle: true, write: false, platform: 'node', format: 'esm', packages: 'external', jsx: 'automatic',
  plugins: [{ name: 'external-files', setup(builder) {
    builder.onResolve({ filter: /^[^./]/ }, args => args.kind === 'entry-point' ? undefined : ({ path: pathToFileURL(require.resolve(args.path)).href, external: true }));
  } }],
});
const { default: SearchResults } = await import('data:text/javascript;base64,' + Buffer.from(bundle.outputFiles[0].text).toString('base64'));

test('answer-box and organic links use the same external URL allowlist', () => {
  for (const link of ['javascript:alert(1)', 'data:text/html,attack', '/private/file', 'https://user:pass@example.org']) {
    const html = renderToStaticMarkup(createElement(SearchResults, { data: { answerBox: { answer: 'answer', link }, organic: [{ title: 'source', link }] } }));
    assert.equal(new JSDOM(html).window.document.querySelectorAll('a[href]').length, 0);
  }
  const html = renderToStaticMarkup(createElement(SearchResults, { data: { answerBox: { answer: 'answer', link: 'https://example.org/paper' }, organic: [] } }));
  assert.equal(new JSDOM(html).window.document.querySelector('a')?.href, 'https://example.org/paper');
});
