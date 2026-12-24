import type { ReactNode } from 'react'
import { ArrowUpRight } from 'lucide-react'
import ReactMarkdown from 'react-markdown'
import remarkGfm from 'remark-gfm'
import { safeUrl } from '../debate'

function ExternalLink({ url, children, className }: { url: URL | null; children: ReactNode; className?: string }) {
  return url ? (
    <a className={className} href={url.href} title={url.href} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">
      {children}
    </a>
  ) : <span>{children}</span>
}

export function Markdown({ children, className = '' }: { children: string; className?: string }) {
  return (
    <div className={`markdown ${className}`}>
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        skipHtml
        urlTransform={(url) => safeUrl(url)?.href ?? ''}
        components={{
          a: ({ href, children: label }) => <ExternalLink url={safeUrl(href ?? '')}>{label}</ExternalLink>,
          img: () => null,
        }}
      >
        {children}
      </ReactMarkdown>
    </div>
  )
}

export function SourceLink({ url, title }: { url: string; title?: string | null }) {
  const safe = safeUrl(url)
  return (
    <ExternalLink url={safe} className="source-link">
      {title || safe?.hostname || url}{safe && <ArrowUpRight size={13} aria-hidden="true" />}
    </ExternalLink>
  )
}

export function MarkdownList({ items, empty }: { items: string[]; empty: string }) {
  if (!items.length) return <p className="muted">{empty}</p>
  return <ul className="markdown-list">{items.map((item, index) => <li key={index}><Markdown>{item}</Markdown></li>)}</ul>
}
