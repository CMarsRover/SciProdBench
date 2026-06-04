import { useMemo } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import rehypeRaw from 'rehype-raw';
import { prepareReportMarkdown } from '../../utils/markdown';

interface MarkdownRendererProps {
  content: string;
}

export default function MarkdownRenderer({ content }: MarkdownRendererProps) {
  // Pre-render math to KaTeX HTML and rewrite citations before markdown parsing.
  const prepared = useMemo(() => prepareReportMarkdown(content), [content]);
  return (
    <div className="markdown-content prose prose-sm max-w-none">
      <ReactMarkdown remarkPlugins={[remarkGfm]} rehypePlugins={[rehypeRaw]}>
        {prepared}
      </ReactMarkdown>
    </div>
  );
}
