import { AlignmentType, Document, HeadingLevel, Packer, Paragraph, TextRun } from 'docx';
import { formatDate } from '@/lib/utils';
import type { Report, Source } from '@/types';

interface InlineRun {
  text: string;
  bold?: boolean;
}

function parseInline(text: string): InlineRun[] {
  const runs: InlineRun[] = [];
  const pattern = /(\*\*[^*]+\*\*|\[\[\d+\]\])/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) runs.push({ text: text.slice(lastIndex, match.index) });
    const token = match[0];
    if (token.startsWith('**')) {
      runs.push({ text: token.slice(2, -2), bold: true });
    } else {
      runs.push({ text: `[${token.slice(2, -2)}]` });
    }
    lastIndex = match.index + token.length;
  }
  if (lastIndex < text.length) runs.push({ text: text.slice(lastIndex) });
  return runs.length ? runs : [{ text: '' }];
}

export function reportToPlainText(report: Report, sources: Source[]) {
  const lines: string[] = [report.title, '', report.subtitle, ''];
  report.sections.forEach((section, index) => {
    lines.push(`${index + 1}. ${section.title}`, '');
    section.content.forEach((paragraph) => {
      lines.push(parseInline(paragraph).map((run) => run.text).join(''), '');
    });
    (section.bullets ?? []).forEach((bullet) => {
      lines.push(`- ${parseInline(bullet).map((run) => run.text).join('')}`);
    });
    if (section.bullets?.length) lines.push('');
  });
  if (sources.length) {
    lines.push('References', '');
    sources.forEach((source, index) => {
      lines.push(`[${index + 1}] ${source.author ? `${source.author}. ` : ''}${source.title}. ${source.domain}, ${formatDate(source.publishedAt)}. ${source.url}`);
    });
  }
  return lines.join('\n').trim();
}

export async function copyReportToClipboard(report: Report, sources: Source[]) {
  const text = reportToPlainText(report, sources);
  if (navigator.clipboard?.writeText) {
    try {
      await navigator.clipboard.writeText(text);
      return;
    } catch {
      // Fall back to a temporary textarea below.
    }
  }
  const textarea = document.createElement('textarea');
  textarea.value = text;
  textarea.setAttribute('readonly', 'true');
  textarea.style.position = 'fixed';
  textarea.style.opacity = '0';
  document.body.appendChild(textarea);
  textarea.select();
  const copied = document.execCommand('copy');
  textarea.remove();
  if (!copied) throw new Error('Clipboard access is not available in this browser.');
}

function inlineRuns(text: string, size = 22, color = '27272A') {
  return parseInline(text).map(
    (run) =>
      new TextRun({
        text: run.text,
        bold: run.bold,
        font: 'Calibri',
        size,
        color,
      }),
  );
}

function slugify(value: string) {
  return (
    value
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '')
      .slice(0, 64) || 'research-report'
  );
}

export async function exportReportAsDocx(report: Report, sources: Source[], authorName: string) {
  const children: Paragraph[] = [];

  children.push(
    new Paragraph({
      heading: HeadingLevel.TITLE,
      spacing: { after: 140 },
      children: [new TextRun({ text: report.title, font: 'Calibri', size: 44, bold: true, color: '18181B' })],
    }),
  );
  children.push(
    new Paragraph({
      spacing: { after: 220 },
      children: [new TextRun({ text: report.subtitle, font: 'Calibri', size: 24, italics: true, color: '52525B' })],
    }),
  );
  children.push(
    new Paragraph({
      spacing: { after: 120 },
      children: [
        new TextRun({
          text: `Prepared by ${authorName}  ·  ${formatDate(report.createdAt, { month: 'long', day: 'numeric', year: 'numeric' })}  ·  ${report.readingTimeMinutes} min read  ·  ${sources.length} references`,
          font: 'Calibri',
          size: 18,
          color: '71717A',
        }),
      ],
    }),
  );
  children.push(new Paragraph({ spacing: { after: 120 }, children: [] }));

  report.sections.forEach((section, index) => {
    children.push(
      new Paragraph({
        heading: HeadingLevel.HEADING_1,
        spacing: { before: 320, after: 140 },
        children: [
          new TextRun({ text: `${index + 1}. ${section.title}`, font: 'Calibri', size: 30, bold: true, color: '18181B' }),
        ],
      }),
    );
    section.content.forEach((paragraph) => {
      if (!paragraph.trim()) return;
      children.push(
        new Paragraph({
          alignment: AlignmentType.LEFT,
          spacing: { after: 180, line: 330 },
          children: inlineRuns(paragraph),
        }),
      );
    });
    (section.bullets ?? []).forEach((bullet) => {
      children.push(
        new Paragraph({
          bullet: { level: 0 },
          spacing: { after: 100, line: 300 },
          children: inlineRuns(bullet),
        }),
      );
    });
  });

  if (sources.length > 0) {
    children.push(
      new Paragraph({
        heading: HeadingLevel.HEADING_1,
        spacing: { before: 360, after: 140 },
        children: [
          new TextRun({
            text: `${report.sections.length + 1}. References`,
            font: 'Calibri',
            size: 30,
            bold: true,
            color: '18181B',
          }),
        ],
      }),
    );
    sources.forEach((source, index) => {
      children.push(
        new Paragraph({
          spacing: { after: 120, line: 280 },
          children: [
            new TextRun({
              text: `[${index + 1}] ${source.author ? `${source.author}. ` : ''}${source.title}. ${source.domain}, ${formatDate(source.publishedAt)}. ${source.url}`,
              font: 'Calibri',
              size: 18,
              color: '3F3F46',
            }),
          ],
        }),
      );
    });
  }

  const doc = new Document({
    creator: authorName,
    title: report.title,
    description: report.subtitle,
    sections: [
      {
        properties: {
          page: { margin: { top: 1080, right: 1080, bottom: 1080, left: 1080 } },
        },
        children,
      },
    ],
  });

  const blob = await Packer.toBlob(doc);
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `${slugify(report.title)}.docx`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1500);
}
