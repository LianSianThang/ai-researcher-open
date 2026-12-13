import type { KeyProvider, OutputGenre, SearchProviderName, SourceType, VerdictLabel } from './types';

export const SOURCE_TYPES: SourceType[] = [
  'journal_article',
  'book',
  'book_chapter',
  'conference_paper',
  'preprint',
  'report',
  'webpage',
  'thesis',
  'dataset',
  'other',
];

export const SOURCE_TYPE_LABELS: Record<SourceType, string> = {
  journal_article: 'Journal article',
  book: 'Book',
  book_chapter: 'Book chapter',
  conference_paper: 'Conference paper',
  preprint: 'Preprint',
  report: 'Report',
  webpage: 'Web page',
  thesis: 'Thesis',
  dataset: 'Dataset',
  other: 'Other',
};

export const OUTPUT_GENRES: OutputGenre[] = [
  'essay',
  'literature_review',
  'research_report',
  'debate_brief',
  'annotated_bibliography',
];

export const OUTPUT_GENRE_LABELS: Record<OutputGenre, string> = {
  essay: 'Essay',
  literature_review: 'Literature review',
  research_report: 'Research report',
  debate_brief: 'Debate brief',
  annotated_bibliography: 'Annotated bibliography',
};

export const SEARCH_PROVIDERS: SearchProviderName[] = [
  'openalex',
  'crossref',
  'semantic_scholar',
  'arxiv',
];

export const PROVIDER_LABELS: Record<string, string> = {
  openalex: 'OpenAlex',
  crossref: 'Crossref',
  semantic_scholar: 'Semantic Scholar',
  arxiv: 'arXiv',
  manual: 'Manual',
  upload: 'PDF upload',
  import: 'Web import',
  openai: 'OpenAI',
  anthropic: 'Anthropic',
  ollama: 'Ollama',
  custom: 'OpenAI-compatible',
  platform: 'Platform model',
};

export const KEY_PROVIDERS: KeyProvider[] = ['openai', 'anthropic', 'ollama', 'custom'];

export const KEY_PROVIDER_DEFAULTS: Record<
  KeyProvider,
  { label: string; model: string; baseUrl: string; needsKey: boolean }
> = {
  openai: {
    label: 'OpenAI',
    model: 'gpt-4o-mini',
    baseUrl: 'https://api.openai.com/v1',
    needsKey: true,
  },
  anthropic: {
    label: 'Anthropic',
    model: 'claude-3-5-haiku-latest',
    baseUrl: 'https://api.anthropic.com',
    needsKey: true,
  },
  ollama: {
    label: 'Ollama (local)',
    model: 'llama3.1:8b',
    baseUrl: 'http://127.0.0.1:11434',
    needsKey: false,
  },
  custom: {
    label: 'OpenAI-compatible',
    model: '',
    baseUrl: 'http://127.0.0.1:11434/v1',
    needsKey: true,
  },
};

export function confidencePercent(verdict: { confidence: number }): number {
  const raw = verdict.confidence <= 1 ? verdict.confidence * 100 : verdict.confidence;
  return Math.max(0, Math.min(100, Math.round(raw)));
}

export const VERDICT_LABELS: Record<VerdictLabel, string> = {
  supported: 'Supported',
  leaning_supported: 'Leaning supported',
  contested: 'Contested',
  leaning_opposed: 'Leaning opposed',
  opposed: 'Opposed',
  insufficient: 'Insufficient evidence',
};

export const VERDICT_TONES: Record<VerdictLabel, 'success' | 'warning' | 'danger' | 'neutral'> = {
  supported: 'success',
  leaning_supported: 'success',
  contested: 'warning',
  leaning_opposed: 'warning',
  opposed: 'danger',
  insufficient: 'neutral',
};

export const EXPORT_FORMATS = [
  {
    id: 'md',
    label: 'Markdown',
    description: 'Portable notes for Obsidian, GitHub or any text editor.',
    extension: 'md',
  },
  {
    id: 'html',
    label: 'HTML',
    description: 'A self-contained page you can open in any browser.',
    extension: 'html',
  },
  {
    id: 'docx',
    label: 'Word document',
    description: 'An editable .docx with your references and debate notes.',
    extension: 'docx',
  },
  {
    id: 'bibtex',
    label: 'BibTeX',
    description: 'Import the source library into LaTeX or a reference manager.',
    extension: 'bib',
  },
] as const;
