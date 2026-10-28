import assert from 'node:assert/strict';
import test from 'node:test';
import { JSDOM } from 'jsdom';

const dom = new JSDOM('<!doctype html><html><body></body></html>');
Object.assign(globalThis, { window: dom.window, document: dom.window.document, Element: dom.window.Element });
const { sanitizeReportHtml, safeExternalUrl, buildReportExport } = await import('../src/utils/safeReport');

function parsed(html: string) { return new JSDOM(html).window.document; }

test('URL allowlist rejects scripts, relative URLs, controls, credentials and data', () => {
  for (const url of ['javascript:alert(1)', 'data:text/html,x', '//example.org', '/file', 'https://user:pass@example.org', 'https://example.org\nx', 'file:///tmp/x', 'blob:https://example.org/x']) assert.equal(safeExternalUrl(url), null);
  assert.equal(safeExternalUrl('https://example.org/path?q=1'), 'https://example.org/path?q=1');
});

test('raw HTML is inert; images never load; unsafe Markdown links lose href', () => {
  const html = sanitizeReportHtml('<script>alert(1)</script><img src="https://evil.test/pixel" onerror="alert(1)"><iframe src="https://evil.test"></iframe>\n\n![track](https://evil.test/pixel) [bad](javascript:alert%281%29) [safe](https://example.org)', 'run-1');
  const doc = parsed(html);
  assert.equal(doc.querySelector('script,img,iframe,style,[onerror],[style]'), null);
  assert.match(doc.body.textContent!, /图片未加载/);
  const anchors = [...doc.querySelectorAll('a')];
  assert.equal(anchors.find((a) => a.textContent === 'bad')?.getAttribute('href'), null);
  assert.equal(anchors.find((a) => a.textContent === 'safe')?.rel, 'noopener noreferrer');
});

test('math and scoped citations survive while code remains literal', () => {
  const content = 'Energy \\(E=mc^2\\) [[1]]\n\n[[1]] Paper https://example.org\n\n`[[1]] \\(x\\)`';
  const first = parsed(sanitizeReportHtml(content, 'task/a'));
  const second = parsed(sanitizeReportHtml(content, 'task?a'));
  assert.ok(first.querySelector('math'));
  assert.equal(first.querySelector('annotation')?.textContent, 'E=mc^2');
  const href = first.querySelector('sup a')!.getAttribute('href')!;
  assert.ok(first.getElementById(href.slice(1)));
  assert.notEqual(href, second.querySelector('sup a')!.getAttribute('href'));
  assert.match(first.querySelector('code')!.textContent!, /\[\[1\]\]/);
});

test('untrusted math cannot emit links, HTML attributes, styles or images', () => {
  const doc = parsed(sanitizeReportHtml('\\(\\href{javascript:alert(1)}{bad}\\) \\(\\htmlStyle{background:url(https://evil.test)}{x}\\) \\(\\includegraphics{https://evil.test/pixel}\\)', 'math'));
  assert.equal(doc.querySelector('a[href],img,iframe,[style],[onclick]'), null);
});

test('HTML export escapes title and plain-text activity and has restrictive CSP', () => {
  const html = buildReportExport({ title: '</title><script>alert(1)</script>', content: '[bad](data:text/html,x)\n\n<style>body{display:none}</style>', scopeId: 'x', activities: ['</pre><img src=x onerror=alert(1)>'] }, 'html');
  const doc = parsed(html);
  assert.equal(doc.querySelector('script,img,style,iframe'), null);
  assert.match(doc.querySelector('meta[http-equiv]')!.getAttribute('content')!, /default-src 'none'/);
  assert.match(doc.querySelector('pre')!.textContent!, /<img/);
});

test('Markdown export cannot resurrect HTML or active URLs on re-render', () => {
  const markdown = buildReportExport({ title: '# <img src=x>', content: '<script>alert(1)</script>\n\n[bad](javascript:alert%281%29)\n\n![pixel](https://evil.test/x)\n\n**安全正文**', scopeId: 'x', activities: ['<iframe src="https://evil.test"></iframe>'] }, 'markdown');
  const doc = parsed(sanitizeReportHtml(markdown, 'export'));
  assert.equal(doc.querySelector('script,img,iframe'), null);
  assert.equal(doc.querySelector('a[href]'), null);
  assert.match(doc.body.textContent!, /安全正文/);
});

test('Markdown export preserves table, math, citations and fenced code structure', () => {
  const content = '| 项目 | 数值 |\n| --- | --- |\n| 能量 | 3 |\n\n公式 \\(E=mc^2\\) [[1]]\n\n[[1]] Paper https://example.org\n\n```html\n<script>literal</script>\n```';
  const markdown = buildReportExport({ title: '报告', content, scopeId: 'run' }, 'markdown');
  assert.match(markdown, /\| --- \| --- \|/);
  assert.ok(markdown.includes('\\(E=mc^2\\)'));
  assert.ok(markdown.includes('[[1]]'));
  const doc = parsed(sanitizeReportHtml(markdown, 'roundtrip'));
  assert.equal(doc.querySelectorAll('table tbody tr').length, 1);
  assert.equal(doc.querySelector('annotation')?.textContent, 'E=mc^2');
  assert.ok(doc.querySelector('sup a'));
  assert.equal(doc.querySelector('script'), null);
  assert.match(doc.querySelector('pre code')!.textContent!, /<script>literal<\/script>/);
});
