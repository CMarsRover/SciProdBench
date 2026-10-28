import { useId, useMemo } from 'react';
import { sanitizeReportHtml } from '../../utils/safeReport';

export default function MarkdownRenderer({ content }: { content: string }) {
  const scope = useId();
  const html = useMemo(() => sanitizeReportHtml(content, scope), [content, scope]);
  return <div className="markdown-content prose prose-sm max-w-none" dangerouslySetInnerHTML={{ __html: html }} />;
}
