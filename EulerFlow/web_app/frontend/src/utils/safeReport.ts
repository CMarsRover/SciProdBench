import DOMPurify from 'dompurify';
import { Marked } from 'marked';
import katex from 'katex';

const escapeHtml = (value: string) => value.replace(/[&<>"']/g, (char) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[char]!);

/** Only explicit web URLs are navigable; relative, credentials and control characters are rejected. */
export function safeExternalUrl(value: string): string | null {
  if (!/^https?:\/\//i.test(value) || /[\u0000-\u0020\u007f]/.test(value)) return null;
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) && !url.username && !url.password ? url.href : null;
  } catch { return null; }
}

function scopePrefix(scopeId: string): string {
  return `report-${Array.from(scopeId).map((char) => char.codePointAt(0)!.toString(16)).join('-')}-ref-`;
}

/** Browser-only renderer. Raw HTML is text; only our trusted math is inserted after sanitization. */
export function sanitizeReportHtml(content: string, scopeId: string): string {
  let marker = 'EULERFLOWTRUSTEDMATH';
  while (content.includes(marker)) marker += 'X';
  const formulas: string[] = [];
  const prefix = scopePrefix(scopeId);
  const parser = new Marked({ gfm: true, breaks: false });
  parser.use({
    renderer: {
      html: ({ text }) => escapeHtml(text),
      image: ({ text }) => `<span>[图片未加载：${escapeHtml(text)}]</span>`,
    },
    extensions: [
      {
        name: 'reportMath', level: 'inline',
        start: (source) => source.search(/\\[([]|\$\$/),
        tokenizer(source) {
          const match = /^(?:\\\(([\s\S]+?)\\\)|\\\[([\s\S]+?)\\\]|\$\$([\s\S]+?)\$\$)/.exec(source);
          if (match) return { type: 'reportMath', raw: match[0], tex: match[1] ?? match[2] ?? match[3], display: !match[1] };
        },
        renderer(token) {
          // Native MathML keeps exported formulas readable without remote fonts/CSS.
          const html = katex.renderToString(token.tex, { trust: false, strict: 'error', throwOnError: false, output: 'mathml', displayMode: token.display, maxExpand: 500, maxSize: 20 });
          formulas.push(DOMPurify.sanitize(html, {
            USE_PROFILES: { html: true, mathMl: true },
            ADD_TAGS: ['annotation'],
            ADD_ATTR: ['encoding'],
            FORBID_TAGS: ['a', 'img', 'style', 'svg'],
            FORBID_ATTR: ['style', 'href', 'src', 'xlink:href'],
            ALLOW_DATA_ATTR: false,
          }));
          return `${marker}${formulas.length - 1}END`;
        },
      },
      {
        name: 'reportReference', level: 'block',
        // Marked calls start with source.slice(1); matching ^ there would split
        // an inline code span beginning with `[[n]]` into a fake reference row.
        start: (source) => {
          const index = source.search(/\n\[\[\d+\]\]\s+/);
          return index < 0 ? -1 : index + 1;
        },
        tokenizer(source) {
          const match = /^\[\[(\d+)\]\]\s+([^\n]*)(?:\n|$)/.exec(source);
          if (match) return { type: 'reportReference', raw: match[0], number: match[1], tokens: this.lexer.inlineTokens(match[2]) };
        },
        renderer(token) { return `<p id="${prefix}${token.number}"><strong>[${token.number}]</strong> ${this.parser.parseInline(token.tokens!)}</p>`; },
      },
      {
        name: 'reportCitation', level: 'inline',
        start: (source) => source.indexOf('[['),
        tokenizer(source) {
          const match = /^\[\[(\d+)\]\]/.exec(source);
          if (match) return { type: 'reportCitation', raw: match[0], number: match[1] };
        },
        renderer(token) { return `<sup><a href="#${prefix}${token.number}" aria-label="引用 ${token.number}">[${token.number}]</a></sup>`; },
      },
    ],
  });
  const fragment = DOMPurify.sanitize(parser.parse(content, { async: false }), {
    ALLOWED_TAGS: ['p', 'br', 'hr', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6', 'strong', 'em', 'del', 'blockquote', 'pre', 'code', 'ul', 'ol', 'li', 'table', 'thead', 'tbody', 'tr', 'th', 'td', 'a', 'sup', 'span'],
    ALLOWED_ATTR: ['href', 'id', 'aria-label', 'start'],
    ALLOW_DATA_ATTR: false,
    RETURN_DOM_FRAGMENT: true,
  });
  fragment.querySelectorAll('[id]').forEach((element) => {
    if (!element.id.startsWith(prefix)) element.removeAttribute('id');
  });
  fragment.querySelectorAll('a').forEach((anchor) => {
    const href = anchor.getAttribute('href') ?? '';
    if (href.startsWith(`#${prefix}`) && /^\d+$/.test(href.slice(prefix.length + 1))) return;
    const safe = safeExternalUrl(href);
    if (safe) {
      anchor.href = safe;
      anchor.target = '_blank';
      anchor.rel = 'noopener noreferrer';
      anchor.referrerPolicy = 'no-referrer';
    } else anchor.removeAttribute('href');
  });
  const container = document.createElement('div');
  container.append(fragment);
  return container.innerHTML.replace(new RegExp(`${marker}(\\d+)END`, 'g'), (_, index: string) => formulas[Number(index)] ?? '');
}

interface ReportExport { title: string; content: string; scopeId: string; activities?: string[] }

export function buildReportExport(report: ReportExport, format: 'html' | 'markdown'): string {
  const html = sanitizeReportHtml(report.content, report.scopeId);
  const activities = report.activities ?? [];
  if (format === 'html') {
    const trace = activities.length ? `<section><h2>研究过程</h2><pre>${escapeHtml(activities.join('\n'))}</pre></section>` : '';
    return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><meta http-equiv="Content-Security-Policy" content="default-src 'none'; base-uri 'none'; form-action 'none'"><title>${escapeHtml(report.title)}</title></head><body><h1>${escapeHtml(report.title)}</h1><main>${html}</main>${trace}</body></html>`;
  }
  const container = document.createElement('div');
  container.innerHTML = html;
  // Export Markdown from the clean tree, never the original untrusted HTML source.
  const text = (value: string) => value.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/[\\`*_{}\[\]()#+.!|~-]/g, '\\$&');
  const serialize = (node: Node): string => {
    if (node.nodeType === 3) return text(node.textContent ?? '');
    if (!(node instanceof Element)) return '';
    if (node.tagName.toLowerCase() === 'math') {
      const tex = node.querySelector('annotation')?.textContent;
      if (!tex) return text(node.textContent ?? '');
      // HTML metacharacters stay inert even in Markdown readers without math support.
      return node.getAttribute('display') === 'block' ? `\n$$\n${escapeHtml(tex)}\n$$\n` : `\\(${escapeHtml(tex)}\\)`;
    }
    if (node.tagName === 'PRE') {
      const source = node.textContent ?? '';
      const fence = '`'.repeat(Math.max(3, ...Array.from(source.matchAll(/`+/g), (match) => match[0].length + 1)));
      return `\n${fence}\n${source}\n${fence}\n\n`;
    }
    if (node.tagName === 'TABLE') {
      const rows = Array.from(node.querySelectorAll('tr')).map((row) => Array.from(row.children).map((cell) => Array.from(cell.childNodes).map(serialize).join('').trim().replace(/\n/g, ' ')));
      if (!rows.length) return '';
      const width = Math.max(...rows.map((row) => row.length));
      const rowText = (row: string[]) => `| ${Array.from({ length: width }, (_, index) => row[index] ?? '').join(' | ')} |`;
      return `\n${rowText(rows[0])}\n${rowText(Array(width).fill('---'))}\n${rows.slice(1).map(rowText).join('\n')}\n\n`;
    }
    if (node.tagName === 'SUP') {
      const href = node.querySelector('a')?.getAttribute('href') ?? '';
      const number = href.startsWith(`#${scopePrefix(report.scopeId)}`) ? href.slice(scopePrefix(report.scopeId).length + 1) : '';
      if (/^\d+$/.test(number)) return `[[${number}]]`;
    }
    if (node.tagName === 'P' && node.id.startsWith(scopePrefix(report.scopeId))) {
      const number = node.id.slice(scopePrefix(report.scopeId).length);
      return `[[${number}]] ${Array.from(node.childNodes).slice(1).map(serialize).join('').trim()}\n\n`;
    }
    const body = Array.from(node.childNodes).map(serialize).join('');
    if (/^H[1-6]$/.test(node.tagName)) return `\n${'#'.repeat(Number(node.tagName[1]))} ${body}\n\n`;
    if (node.tagName === 'A' && safeExternalUrl(node.getAttribute('href') ?? '')) return `[${body}](<${node.getAttribute('href')!.replace(/</g, '%3C').replace(/>/g, '%3E')}>)`;
    if (node.tagName === 'STRONG') return `**${body}**`;
    if (node.tagName === 'EM') return `*${body}*`;
    if (node.tagName === 'LI') return `\n- ${body}`;
    if (node.tagName === 'BLOCKQUOTE') return `${body.trim().split('\n').map((line) => `> ${line}`).join('\n')}\n\n`;
    if (['P', 'TR', 'UL', 'OL'].includes(node.tagName)) return `${body}\n\n`;
    if (node.tagName === 'BR') return '\n';
    if (['TH', 'TD'].includes(node.tagName)) return `${body} | `;
    return body;
  };
  return `# ${text(report.title)}\n\n${Array.from(container.childNodes).map(serialize).join('')}${activities.length ? `\n## 研究过程\n\n${activities.map((item) => `- ${text(item)}`).join('\n')}` : ''}`;
}
