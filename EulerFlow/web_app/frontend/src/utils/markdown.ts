// Shared report-markdown preprocessing used by BOTH the live renderer
// (MarkdownRenderer / react-markdown) and the HTML export (marked), so the web
// view and the exported file render math + citations identically.
//
// The model emits three non-CommonMark constructs we must normalise before any
// markdown engine sees them:
//   1. LaTeX math with raw delimiters: \( … \) inline, \[ … \] / $$ … $$ block.
//   2. Citation markers: inline `[[1]][[2]]` and a final References list whose
//      lines start with `[[1]] Title … https://url`.
// We pre-render math to static KaTeX HTML (one engine, both ends → pixel-parity)
// and rewrite citations to anchored superscripts. Both downstream engines must
// therefore be allowed to emit raw HTML (react-markdown: rehype-raw; marked:
// HTML passthrough is on by default).

import katex from 'katex';

/** Render one LaTeX snippet to static HTML; fall back to the raw source on error. */
function renderMath(tex: string, displayMode: boolean): string {
  try {
    return katex.renderToString(tex.trim(), {
      displayMode,
      throwOnError: false,
      output: 'html',
    });
  } catch {
    // Keep the original text (with delimiters) so nothing silently vanishes.
    return displayMode ? `\\[${tex}\\]` : `\\(${tex}\\)`;
  }
}

/**
 * Split text into code / non-code segments so we never touch math or citation
 * syntax that lives inside fenced ``` blocks or inline `code` spans.
 * Returns alternating segments; even indices are normal text, odd are verbatim.
 */
function protectCode(text: string): { segments: string[]; isCode: boolean[] } {
  // Fenced blocks first (greedy per-fence), then inline spans.
  const pattern = /(```[\s\S]*?```|~~~[\s\S]*?~~~|`[^`\n]+`)/g;
  const segments: string[] = [];
  const isCode: boolean[] = [];
  let last = 0;
  let m: RegExpExecArray | null;
  while ((m = pattern.exec(text)) !== null) {
    if (m.index > last) {
      segments.push(text.slice(last, m.index));
      isCode.push(false);
    }
    segments.push(m[0]);
    isCode.push(true);
    last = m.index + m[0].length;
  }
  if (last < text.length) {
    segments.push(text.slice(last));
    isCode.push(false);
  }
  return { segments, isCode };
}

/** Replace \[…\], $$…$$, \(…\) math delimiters with rendered KaTeX HTML. */
function transformMath(text: string): string {
  // Block math: \[ … \] and $$ … $$ (may span lines).
  let out = text.replace(/\\\[([\s\S]+?)\\\]/g, (_, tex) => renderMath(tex, true));
  out = out.replace(/\$\$([\s\S]+?)\$\$/g, (_, tex) => renderMath(tex, true));
  // Inline math: \( … \) only (single `$` is intentionally NOT treated as math
  // to avoid mangling prose like "$5" or "$x").
  out = out.replace(/\\\(([\s\S]+?)\\\)/g, (_, tex) => renderMath(tex, false));
  return out;
}

const URL_RE = /(https?:\/\/[^\s)]+)/g;

/** Turn the final `[[n]] Title … url` reference lines into anchored, linkified rows. */
function transformReferenceLines(text: string): string {
  return text.replace(/^\[\[(\d+)\]\]\s*(.*)$/gm, (_, n: string, rest: string) => {
    const linked = rest.replace(URL_RE, (u) => `[${u}](${u})`);
    // <a id> anchor target + bold [n] label, keep the rest as markdown.
    return `<a id="ref-${n}"></a>**[${n}]** ${linked}`;
  });
}

/** Turn inline `[[n]]` markers (not at line start) into clickable superscripts. */
function transformInlineCitations(text: string): string {
  return text.replace(/\[\[(\d+)\]\]/g, (_, n: string) => {
    return `<sup class="cite"><a href="#ref-${n}">${n}</a></sup>`;
  });
}

/**
 * Normalise report markdown: render math to KaTeX HTML and rewrite citations.
 * Pure function — safe to call on every render (memoise at the call site).
 */
export function prepareReportMarkdown(text: string): string {
  if (!text) return '';
  // Reference lines first (line-anchored), before inline `[[n]]` rewriting eats them.
  const withRefs = transformReferenceLines(text);
  const { segments, isCode } = protectCode(withRefs);
  return segments
    .map((seg, i) => {
      if (isCode[i]) return seg;
      return transformInlineCitations(transformMath(seg));
    })
    .join('');
}
