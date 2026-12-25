import { Fragment, type ReactNode } from 'react';

interface MarkdownViewProps {
  content: string;
}

function renderInline(text: string): ReactNode[] {
  const parts = text.split(/(`[^`]+`|\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('`') && part.endsWith('`') && part.length >= 2) {
      return (
        <code
          key={idx}
          style={{
            background: 'var(--code-inline-bg)',
            padding: '0.1rem 0.35rem',
            borderRadius: '4px',
            fontFamily: 'ui-monospace, SFMono-Regular, Menlo, monospace',
            fontSize: '0.86em',
          }}
        >
          {part.slice(1, -1)}
        </code>
      );
    }
    if (part.startsWith('**') && part.endsWith('**') && part.length >= 4) {
      return <strong key={idx}>{part.slice(2, -2)}</strong>;
    }
    return <Fragment key={idx}>{part}</Fragment>;
  });
}

/**
 * Pure JSX Markdown renderer that avoids raw HTML injection / innerHTML sinks.
 */
export function MarkdownView({ content }: MarkdownViewProps) {
  const lines = content.split('\n');
  const blocks: ReactNode[] = [];
  let i = 0;

  while (i < lines.length) {
    const line = lines[i];

    if (line.trim().startsWith('```')) {
      const codeLines: string[] = [];
      i += 1;
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i]);
        i += 1;
      }
      i += 1;
      blocks.push(
        <pre key={`code-${i}`} className="code-block">
          <code>{codeLines.join('\n')}</code>
        </pre>,
      );
      continue;
    }

    if (line.startsWith('### ')) {
      blocks.push(
        <h4 key={`h3-${i}`} style={{ margin: '0.85rem 0 0.35rem', fontSize: '1rem' }}>
          {renderInline(line.slice(4))}
        </h4>,
      );
      i += 1;
      continue;
    }
    if (line.startsWith('## ')) {
      blocks.push(
        <h3 key={`h2-${i}`} style={{ margin: '1rem 0 0.4rem', fontSize: '1.12rem' }}>
          {renderInline(line.slice(3))}
        </h3>,
      );
      i += 1;
      continue;
    }
    if (line.startsWith('# ')) {
      blocks.push(
        <h2 key={`h1-${i}`} style={{ margin: '1rem 0 0.5rem', fontSize: '1.25rem' }}>
          {renderInline(line.slice(2))}
        </h2>,
      );
      i += 1;
      continue;
    }

    if (/^\s*[-*]\s+/.test(line)) {
      const items: string[] = [];
      while (i < lines.length && /^\s*[-*]\s+/.test(lines[i])) {
        items.push(lines[i].replace(/^\s*[-*]\s+/, ''));
        i += 1;
      }
      blocks.push(
        <ul key={`ul-${i}`} style={{ margin: '0.35rem 0', paddingInlineStart: '1.25rem' }}>
          {items.map((item, idx) => (
            <li key={idx} style={{ marginBlock: '0.2rem' }}>
              {renderInline(item)}
            </li>
          ))}
        </ul>,
      );
      continue;
    }

    if (!line.trim()) {
      i += 1;
      continue;
    }

    blocks.push(
      <p key={`p-${i}`} style={{ margin: '0.4rem 0' }}>
        {renderInline(line)}
      </p>,
    );
    i += 1;
  }

  return <div style={{ fontSize: '0.94rem', color: 'var(--text-primary)' }}>{blocks}</div>;
}
