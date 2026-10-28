import { safeExternalUrl } from '../../utils/safeReport';
import { ExternalLink, Sparkles } from 'lucide-react';
import { domainOf, faviconForUrl, type SearchHit, type SearchParsed } from '../../utils/blocks';
import MarkdownRenderer from '../common/MarkdownRenderer';

function Favicon({ url, alt }: { url: string; alt?: string }) {
  const src = faviconForUrl(url);
  if (!src) return <span className="text-xs">🌐</span>;
  return (
    <img
      src={src}
      alt={alt || ''}
      className="h-4 w-4 flex-shrink-0 rounded-sm bg-white shadow-sm"
      onError={(e) => {
        (e.target as HTMLImageElement).style.visibility = 'hidden';
      }}
    />
  );
}

function HitRow({ hit }: { hit: SearchHit }) {
  const url = hit.link || hit.url || '';
  const domain = domainOf(url);
  return (
    <a
      href={safeExternalUrl(url) || undefined}
      target="_blank"
      rel="noopener noreferrer"
      className="group block rounded-lg border border-[#e7ddcf] bg-white/60 px-3 py-2 transition-colors hover:border-[var(--euler-sage)] hover:bg-white"
    >
      <div className="flex items-center gap-1.5 text-[11px] text-[#9a948c]">
        <Favicon url={url} alt={domain} />
        <span className="truncate">{domain}</span>
        {hit.date && <span className="flex-shrink-0">· {hit.date}</span>}
      </div>
      <div className="mt-0.5 truncate text-sm font-medium text-[var(--euler-blue)] group-hover:underline">
        {hit.title || url}
      </div>
      {hit.snippet && <p className="mt-0.5 line-clamp-2 text-xs leading-relaxed text-[#6f665d]">{hit.snippet}</p>}
    </a>
  );
}

/** Rich Serper-style search results: answer box + knowledge graph + organic hits. */
export default function SearchResults({ data }: { data: SearchParsed }) {
  const { answerBox, knowledgeGraph, organic } = data;
  const answer = answerBox?.answer || answerBox?.snippet;

  return (
    <div className="space-y-2">
      {answer && (
        <div className="rounded-lg border border-[#c7d4cb] bg-[#eef4ef] px-3 py-2">
          <div className="mb-1 flex items-center gap-1.5 text-xs font-medium text-[var(--euler-sage)]">
            <Sparkles className="h-3.5 w-3.5" /> 直接答案
          </div>
          <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
            <MarkdownRenderer content={answer} />
          </div>
          {answerBox?.link && (
            <a href={safeExternalUrl(answerBox.link) || undefined} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex items-center gap-1 text-xs text-[var(--euler-blue)] hover:underline">
              <ExternalLink className="h-3 w-3" /> {domainOf(answerBox.link)}
            </a>
          )}
        </div>
      )}

      {knowledgeGraph?.title && (
        <div className="rounded-lg border border-[#e0d6c8] bg-white/70 px-3 py-2">
          <div className="text-sm font-semibold text-[var(--euler-graphite)]">{knowledgeGraph.title}</div>
          {knowledgeGraph.type && <div className="text-[11px] text-[#9a948c]">{knowledgeGraph.type}</div>}
          {knowledgeGraph.description && (
            <p className="mt-1 text-xs leading-relaxed text-[#6f665d]">{knowledgeGraph.description}</p>
          )}
          {knowledgeGraph.attributes && (
            <dl className="mt-1.5 grid grid-cols-[auto,1fr] gap-x-3 gap-y-0.5 text-xs">
              {Object.entries(knowledgeGraph.attributes).slice(0, 6).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-[#9a948c]">{k}</dt>
                  <dd className="truncate text-[#6f665d]">{String(v)}</dd>
                </div>
              ))}
            </dl>
          )}
        </div>
      )}

      {organic.length > 0 && (
        <>
          <div className="text-xs text-[#8a8176]">找到 {organic.length} 条结果</div>
          <div className="flex flex-col gap-1.5">
            {organic.map((hit, idx) => (
              <HitRow key={idx} hit={hit} />
            ))}
          </div>
        </>
      )}
    </div>
  );
}
