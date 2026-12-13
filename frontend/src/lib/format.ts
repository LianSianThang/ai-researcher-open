import type { Author, Source, SourceType } from './types';

export function formatDate(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  return date.toLocaleString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatRelative(value: string | null | undefined): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return '—';
  const diff = Date.now() - date.getTime();
  const minutes = Math.round(diff / 60_000);
  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes} min ago`;
  const hours = Math.round(minutes / 60);
  if (hours < 24) return `${hours} h ago`;
  const days = Math.round(hours / 24);
  if (days < 30) return `${days} d ago`;
  return formatDate(value);
}

export function authorList(authors: Author[]): string {
  if (!authors.length) return 'Unknown author';
  if (authors.length === 1) return authors[0]!.family;
  if (authors.length === 2) return `${authors[0]!.family} & ${authors[1]!.family}`;
  if (authors.length === 3) {
    return `${authors[0]!.family}, ${authors[1]!.family} & ${authors[2]!.family}`;
  }
  return `${authors[0]!.family} et al.`;
}

export function initials(name: string): string {
  return name
    .trim()
    .split(/\s+/)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase() ?? '')
    .join('');
}

const MONTHS = [
  'January',
  'February',
  'March',
  'April',
  'May',
  'June',
  'July',
  'August',
  'September',
  'October',
  'November',
  'December',
];

function clean(value: string | null | undefined): string {
  return (value ?? '').replace(/\s+/g, ' ').trim();
}

function cleanTitle(value: string | null | undefined): string {
  return clean(value).replace(/\.$/, '');
}

function initialsFor(given: string | null | undefined): string {
  if (!given) return '';
  return given
    .split(/[\s.]+/)
    .filter(Boolean)
    .map((part) => `${part[0]!.toUpperCase()}.`)
    .join(' ');
}

function referenceAuthor(author: Author): string {
  const family = clean(author.family);
  const given = initialsFor(author.given);
  return given ? `${family}, ${given}` : family;
}

function authorsReference(authors: Author[]): string {
  const names = authors.filter((author) => clean(author.family)).map(referenceAuthor);
  if (!names.length) return '';
  if (names.length === 1) return names[0]!;
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  if (names.length === 3) return `${names[0]}, ${names[1]} and ${names[2]}`;
  return `${names[0]} et al.`;
}

function authorsInText(authors: Author[]): string {
  const names = authors.filter((author) => clean(author.family)).map((author) => clean(author.family));
  if (!names.length) return '';
  if (names.length === 1) return names[0]!;
  if (names.length === 2) return `${names[0]} and ${names[1]}`;
  if (names.length === 3) return `${names[0]}, ${names[1]} and ${names[2]}`;
  return `${names[0]} et al.`;
}

function shortTitle(title: string): string {
  return cleanTitle(title).split(/\s+/).slice(0, 6).join(' ') || 'Untitled';
}

function normalizeDoi(doi: string | null | undefined): string | null {
  const value = clean(doi)
    .replace(/^https?:\/\/doi\.org\//i, '')
    .replace(/^doi:\s*/i, '');
  return value || null;
}

function formatAccessDate(value = new Date()): string {
  return `${value.getDate()} ${MONTHS[value.getMonth()]} ${value.getFullYear()}`;
}

function withFullStop(value: string): string {
  const trimmed = value.trim();
  if (!trimmed) return '';
  return /[.!?]$/.test(trimmed) ? trimmed : `${trimmed}.`;
}

function webTail(source: CitationSource): string {
  const parts: string[] = [];
  const doi = normalizeDoi(source.doi);
  if (doi) parts.push(`doi: ${doi}.`);
  if (source.url) {
    parts.push(`Available at: ${source.url} (Accessed: ${formatAccessDate()}).`);
  }
  return parts.join(' ');
}

export interface CitationSource {
  id?: string;
  title: string;
  authors: Author[];
  year: number | null;
  doi: string | null;
  url: string | null;
  venue: string | null;
  sourceType: SourceType;
  containerTitle?: string | null;
  publisher?: string | null;
  place?: string | null;
  volume?: string | null;
  issue?: string | null;
  pages?: string | null;
  edition?: string | null;
  editors?: Author[];
}

export function citationSourceFromRecord(source: Source): CitationSource {
  return {
    id: source.id,
    title: source.title,
    authors: source.authors,
    year: source.year,
    doi: source.doi,
    url: source.url,
    venue: source.venue,
    sourceType: source.sourceType,
    containerTitle: (source as Source & { containerTitle?: string | null }).containerTitle ?? null,
  };
}

export function formatReference(source: CitationSource, yearSuffix = ''): string {
  const type = source.sourceType;
  const authors = authorsReference(source.authors);
  const year = `(${source.year ?? 'no date'}${yearSuffix})`;
  const title = cleanTitle(source.title);
  const italic = `*${title}*`;
  const quoted = `‘${title}’`;
  const venue = clean(source.venue);
  const container = clean(source.containerTitle);
  const publisher = clean(source.publisher);
  const place = clean(source.place);
  const edition = clean(source.edition);
  const volume = clean(source.volume);
  const issue = clean(source.issue);
  const pages = clean(source.pages);
  const doi = normalizeDoi(source.doi);

  const head = authors ? `${authors} ${year}` : `${quoted} ${year}`;
  const headItalic = authors ? `${authors} ${year} ${italic}` : `${italic} ${year}`;

  if (type === 'journal_article') {
    let text = authors ? `${authors} ${year} ${quoted}` : `${quoted} ${year}`;
    if (venue) text += `, *${venue}*`;
    if (volume) text += `, ${volume}${issue ? `(${issue})` : ''}`;
    if (pages) text += `, pp. ${pages}`;
    text = withFullStop(text);
    if (doi) text += ` doi: ${doi}.`;
    else if (source.url) text += ` ${webTail(source)}`;
    return text;
  }

  if (type === 'book') {
    let text = headItalic;
    if (edition) {
      text += `. ${/edn/i.test(edition) ? edition : `${edition} edn`}`;
    }
    const publication = [place, publisher].filter(Boolean).join(': ');
    if (publication) text += `. ${publication}`;
    text = withFullStop(text);
    if (doi) text += ` doi: ${doi}.`;
    else if (source.url) text += ` ${webTail(source)}`;
    return text;
  }

  if (type === 'book_chapter') {
    let editors = '';
    if (source.editors?.length) {
      const names = authorsReference(source.editors);
      editors = `${names} (${source.editors.length === 1 ? 'ed.' : 'eds'}) `;
    }
    const bookTitle = container || venue || 'Edited volume';
    let text = `${head} ${quoted}, in ${editors}*${bookTitle}*`;
    const publication = [place, publisher].filter(Boolean).join(': ');
    if (publication) text += `. ${publication}`;
    if (pages) text += `, pp. ${pages}`;
    text = withFullStop(text);
    if (doi) text += ` doi: ${doi}.`;
    else if (source.url) text += ` ${webTail(source)}`;
    return text;
  }

  if (type === 'conference_paper') {
    let text = `${head} ${quoted}`;
    if (venue) text += `, *${venue}*`;
    if (pages) text += `, pp. ${pages}`;
    text = withFullStop(text);
    if (doi) text += ` doi: ${doi}.`;
    else if (source.url) text += ` ${webTail(source)}`;
    return text;
  }

  if (type === 'preprint') {
    let text = `${head} ${quoted}. Preprint`;
    if (venue) text += `, *${venue}*`;
    text = withFullStop(text);
    if (doi) text += ` doi: ${doi}.`;
    else if (source.url) text += ` ${webTail(source)}`;
    return text;
  }

  if (type === 'webpage') {
    let text = withFullStop(headItalic);
    if (source.url) text += ` ${webTail(source)}`;
    else if (doi) text += ` doi: ${doi}.`;
    return text;
  }

  if (type === 'report') {
    let text = headItalic;
    const publication = [place, publisher].filter(Boolean).join(': ');
    if (publication) text += `. ${publication}`;
    text = withFullStop(text);
    if (doi) text += ` doi: ${doi}.`;
    else if (source.url) text += ` ${webTail(source)}`;
    return text;
  }

  if (type === 'thesis') {
    let text = `${headItalic}. Thesis`;
    if (publisher) text += `. ${publisher}`;
    text = withFullStop(text);
    if (doi) text += ` doi: ${doi}.`;
    else if (source.url) text += ` ${webTail(source)}`;
    return text;
  }

  if (type === 'dataset') {
    let text = withFullStop(`${headItalic}. Dataset`);
    if (doi) text += ` doi: ${doi}.`;
    else if (source.url) text += ` ${webTail(source)}`;
    return text;
  }

  let text = headItalic;
  const publication = [place, publisher].filter(Boolean).join(': ');
  if (publication) text += `. ${publication}`;
  text = withFullStop(text);
  if (doi) text += ` doi: ${doi}.`;
  else if (source.url) text += ` ${webTail(source)}`;
  return text;
}

export function inTextCitation(source: CitationSource, page?: number | null): string {
  const authors = authorsInText(source.authors);
  const label = authors || `‘${shortTitle(source.title)}’`;
  const year = source.year ?? 'no date';
  return page ? `(${label}, ${year}, p. ${page})` : `(${label}, ${year})`;
}

export function referenceList(sources: Source[]): Array<{ id: string; reference: string }> {
  return sources
    .map((source) => ({ id: source.id, reference: formatReference(citationSourceFromRecord(source)) }))
    .sort((a, b) => a.reference.localeCompare(b.reference, 'en'));
}
