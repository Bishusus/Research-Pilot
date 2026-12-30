import type { ReactNode } from 'react';

interface RichTextProps {
  text: string;
  onCitationClick: (citationNumber: number) => void;
}

/**
 * Renders **bold** spans and [[n]] citation markers inside report prose.
 * Citation markers become accessible buttons that open the linked source.
 */
export function RichText({ text, onCitationClick }: RichTextProps) {
  const parts: ReactNode[] = [];
  const pattern = /(\*\*[^*]+\*\*|\[\[\d+\]\])/g;
  let lastIndex = 0;
  let key = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      parts.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    if (token.startsWith('**')) {
      parts.push(<strong key={`b-${key}`}>{token.slice(2, -2)}</strong>);
    } else {
      const citation = Number(token.slice(2, -2));
      parts.push(
        <button
          key={`c-${key}`}
          type="button"
          className="citation-marker"
          onClick={() => onCitationClick(citation)}
          aria-label={`View citation ${citation}`}
          title={`View citation ${citation}`}
        >
          {citation}
        </button>,
      );
    }
    key += 1;
    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return <>{parts}</>;
}

export function stripReportMarkup(text: string) {
  return text.replace(/\*\*([^*]+)\*\*/g, '$1').replace(/\[\[(\d+)\]\]/g, '[$1]');
}
