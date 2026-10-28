import { safeExternalUrl } from '../../utils/safeReport';
import { AlertCircle, ExternalLink, FileText, Globe } from 'lucide-react';
import { domainOf, faviconForUrl, type ScrapeParsed } from '../../utils/blocks';
import MarkdownRenderer from '../common/MarkdownRenderer';

/** Jina ``scrape_and_extract_info`` result: the read page + extracted info. */
export default function ReadResultCard({ scrape, question }: { scrape: ScrapeParsed; question?: string }) {
  const url = scrape.url;
  const domain = domainOf(url);
  const favicon = faviconForUrl(url);

  return (
    <div className="overflow-hidden rounded-lg border border-[#e0d6c8] bg-white/60">
      <div className="flex items-center gap-2 border-b border-[#eee3d5] bg-[#fbf7ef]/70 px-3 py-1.5">
        {favicon ? (
          <img src={favicon} alt={domain} className="h-4 w-4 flex-shrink-0 rounded-sm" onError={(e) => ((e.target as HTMLImageElement).style.visibility = 'hidden')} />
        ) : (
          <Globe className="h-4 w-4 flex-shrink-0 text-[var(--euler-sage)]" />
        )}
        <a href={safeExternalUrl(url) || undefined} target="_blank" rel="noopener noreferrer" className="flex min-w-0 items-center gap-1 truncate text-xs font-medium text-[var(--euler-blue)] hover:underline">
          <span className="truncate">{domain || url}</span>
          <ExternalLink className="h-3 w-3 flex-shrink-0" />
        </a>
      </div>

      <div className="px-3 py-2">
        {question && (
          <div className="mb-1.5 flex items-start gap-1.5 text-xs text-[#8a8176]">
            <FileText className="mt-0.5 h-3 w-3 flex-shrink-0" />
            <span>提取：{question}</span>
          </div>
        )}

        {!scrape.success ? (
          <div className="flex items-start gap-1.5 rounded border border-[#e3b9a4] bg-[#fff4ee] px-2 py-1.5 text-xs text-[#9d4d2d]">
            <AlertCircle className="mt-0.5 h-3.5 w-3.5 flex-shrink-0" />
            <span>{scrape.error || '抓取失败'}</span>
          </div>
        ) : (
          <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
            <MarkdownRenderer content={scrape.extracted || '（无提取内容）'} />
          </div>
        )}
      </div>

      {(scrape.chars || scrape.tokens) && (
        <div className="border-t border-[#eee3d5] px-3 py-1 text-[11px] text-[#9a948c]">
          {scrape.chars ? `${scrape.chars.toLocaleString()} 字` : ''}
          {scrape.chars && scrape.tokens ? ' · ' : ''}
          {scrape.tokens ? `${scrape.tokens.toLocaleString()} tokens` : ''}
        </div>
      )}
    </div>
  );
}
