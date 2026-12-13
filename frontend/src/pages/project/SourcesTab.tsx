import { useMemo, useRef, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  BookIcon,
  CheckIcon,
  ExternalLinkIcon,
  FileTextIcon,
  GlobeIcon,
  LinkIcon,
  PlusIcon,
  SearchIcon,
  TrashIcon,
  UploadIcon,
} from '../../components/icons';
import { useToast } from '../../components/toast';
import {
  Badge,
  Button,
  Callout,
  ConfirmDialog,
  Dialog,
  EmptyState,
  Field,
  IconButton,
  LoadingPanel,
} from '../../components/ui';
import { ApiError } from '../../lib/api';
import { sourceApi } from '../../lib/endpoints';
import { authorList } from '../../lib/format';
import {
  PROVIDER_LABELS,
  SEARCH_PROVIDERS,
  SOURCE_TYPES,
  SOURCE_TYPE_LABELS,
} from '../../lib/labels';
import type {
  ImportResult,
  ManualSourceInput,
  Project,
  SearchProviderName,
  SearchResult,
  Source,
  SourceType,
} from '../../lib/types';

export function SourcesTab({ project }: { project: Project }) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [filter, setFilter] = useState('');
  const [searchTerm, setSearchTerm] = useState('');
  const [limit, setLimit] = useState(10);
  const [providers, setProviders] = useState<SearchProviderName[]>([...SEARCH_PROVIDERS]);
  const [manualOpen, setManualOpen] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<Source | null>(null);
  const [uploadTitle, setUploadTitle] = useState('');
  const [importUrl, setImportUrl] = useState('');
  const [importTitle, setImportTitle] = useState('');
  const [lastImport, setLastImport] = useState<ImportResult | null>(null);
  const [importError, setImportError] = useState<string | null>(null);

  const sourcesQuery = useQuery({
    queryKey: ['sources', project.id],
    queryFn: () => sourceApi.list(project.id, { limit: 100 }),
  });

  const sources = sourcesQuery.data?.items ?? [];

  const existingKeys = useMemo(() => {
    const keys = new Set<string>();
    for (const source of sources) {
      if (source.doi) keys.add(`doi:${source.doi.toLowerCase()}`);
      keys.add(`title:${source.title.trim().toLowerCase()}`);
    }
    return keys;
  }, [sources]);

  const filtered = useMemo(() => {
    const needle = filter.trim().toLowerCase();
    if (!needle) return sources;
    return sources.filter(
      (source) =>
        source.title.toLowerCase().includes(needle) ||
        authorList(source.authors).toLowerCase().includes(needle) ||
        (source.venue ?? '').toLowerCase().includes(needle) ||
        (source.abstract ?? '').toLowerCase().includes(needle),
    );
  }, [sources, filter]);

  function refreshLibrary() {
    void queryClient.invalidateQueries({ queryKey: ['sources', project.id] });
    void queryClient.invalidateQueries({ queryKey: ['documents', project.id] });
    void queryClient.invalidateQueries({ queryKey: ['project', project.id] });
    void queryClient.invalidateQueries({ queryKey: ['projects'] });
    void queryClient.invalidateQueries({ queryKey: ['library'] });
  }

  const searchMutation = useMutation({
    mutationFn: () => {
      if (!searchTerm.trim()) throw new Error('Enter a search query first.');
      if (!providers.length) throw new Error('Choose at least one search provider.');
      return sourceApi.search(project.id, {
        query: searchTerm.trim(),
        limit,
        providers,
      });
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : error.message || 'Search failed.', 'error');
    },
  });

  const addMutation = useMutation({
    mutationFn: (result: SearchResult) =>
      sourceApi.add(project.id, {
        title: result.title,
        authors: result.authors,
        year: result.year,
        doi: result.doi,
        url: result.url,
        venue: result.venue,
        abstract: result.abstract,
        sourceType: result.sourceType,
        provider: result.provider,
        citedByCount: result.citedByCount,
        extra: result.extra ?? {},
      }),
    onSuccess: (source) => {
      toast(`Added “${source.title}”`, 'success');
      refreshLibrary();
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'Could not add the source.', 'error');
    },
  });

  const removeMutation = useMutation({
    mutationFn: (source: Source) => sourceApi.remove(project.id, source.id),
    onSuccess: () => {
      toast('Source removed', 'success');
      setPendingDelete(null);
      refreshLibrary();
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'Could not remove the source.', 'error');
    },
  });

  const manualMutation = useMutation({
    mutationFn: (input: ManualSourceInput) => sourceApi.add(project.id, input),
    onSuccess: (source) => {
      toast(`Added “${source.title}”`, 'success');
      setManualOpen(false);
      refreshLibrary();
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'Could not add the source.', 'error');
    },
  });

  const uploadMutation = useMutation({
    mutationFn: (file: File) => sourceApi.upload(project.id, file, uploadTitle.trim() || undefined),
    onSuccess: (result) => {
      setLastImport(result);
      setImportError(null);
      setUploadTitle('');
      toast(
        `Indexed ${result.ingest.chunkCount} passages${result.ingest.pageCount ? ` from ${result.ingest.pageCount} pages` : ''}`,
        'success',
      );
      refreshLibrary();
      if (fileInputRef.current) fileInputRef.current.value = '';
    },
    onError: (error) => {
      setImportError(error instanceof ApiError ? error.message : 'Could not read that PDF.');
      setLastImport(null);
    },
  });

  const urlMutation = useMutation({
    mutationFn: () =>
      sourceApi.importUrl(project.id, {
        url: importUrl.trim(),
        title: importTitle.trim() || null,
      }),
    onSuccess: (result) => {
      setLastImport(result);
      setImportError(null);
      setImportUrl('');
      setImportTitle('');
      toast(`Imported and indexed “${result.source.title}”`, 'success');
      refreshLibrary();
    },
    onError: (error) => {
      setImportError(error instanceof ApiError ? error.message : 'Could not import that page.');
      setLastImport(null);
    },
  });

  function toggleProvider(provider: SearchProviderName) {
    setProviders((current) =>
      current.includes(provider)
        ? current.filter((item) => item !== provider)
        : [...current, provider],
    );
  }

  function isAdded(result: SearchResult): boolean {
    if (result.doi && existingKeys.has(`doi:${result.doi.toLowerCase()}`)) return true;
    return existingKeys.has(`title:${result.title.trim().toLowerCase()}`);
  }

  const results = searchMutation.data?.results ?? [];

  return (
    <div className="workspace">
      <div className="stack">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Source library</h2>
              <p className="panel-subtitle">
                {sources.length} saved source{sources.length === 1 ? '' : 's'} ·{' '}
                {sources.filter((source) => source.hasFullText).length} with full text
              </p>
            </div>
            <Button size="sm" icon={<PlusIcon size={15} />} onClick={() => setManualOpen(true)}>
              Add manually
            </Button>
          </div>

          <div className="panel-body" style={{ paddingBottom: 14 }}>
            <div className="search-input">
              <SearchIcon size={15} />
              <input
                className="input"
                placeholder="Filter the library…"
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
                aria-label="Filter saved sources"
              />
            </div>
          </div>

          {sourcesQuery.isPending ? (
            <LoadingPanel label="Loading sources…" />
          ) : sourcesQuery.isError ? (
            <EmptyState
              title="The library could not be loaded"
              description={
                sourcesQuery.error instanceof ApiError
                  ? sourcesQuery.error.message
                  : 'Try refreshing the page.'
              }
            />
          ) : filtered.length === 0 ? (
            <EmptyState
              icon={<BookIcon size={22} />}
              title={sources.length ? 'No sources match that filter' : 'Your library is empty'}
              description={
                sources.length
                  ? 'Try a shorter filter, or add another source.'
                  : 'Search the open scholarly indexes, upload a PDF, or import a web page.'
              }
              action={
                sources.length ? (
                  <Button size="sm" onClick={() => setFilter('')}>
                    Clear filter
                  </Button>
                ) : undefined
              }
            />
          ) : (
            <div className="source-list">
              {filtered.map((source) => (
                <SourceItem
                  key={source.id}
                  source={source}
                  onDelete={() => setPendingDelete(source)}
                />
              ))}
            </div>
          )}
        </section>
      </div>

      <aside className="stack">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Bring in full text</h2>
              <p className="panel-subtitle">
                PDFs and pages are parsed locally, chunked and indexed with FTS5.
              </p>
            </div>
            <UploadIcon size={20} className="panel-head-icon" />
          </div>
          <div className="panel-body stack-sm">
            <input
              ref={fileInputRef}
              type="file"
              accept="application/pdf,.pdf"
              className="visually-hidden"
              onChange={(event) => {
                const file = event.target.files?.[0];
                if (!file) return;
                setImportError(null);
                setLastImport(null);
                if (!file.name.toLowerCase().endsWith('.pdf')) {
                  setImportError('Only PDF uploads are supported here. Use the URL import for web pages.');
                  return;
                }
                uploadMutation.mutate(file);
              }}
            />
            <Button
              icon={<UploadIcon size={16} />}
              loading={uploadMutation.isPending}
              onClick={() => fileInputRef.current?.click()}
              block
            >
              {uploadMutation.isPending ? 'Reading and indexing PDF…' : 'Upload a PDF'}
            </Button>
            <input
              className="input"
              value={uploadTitle}
              onChange={(event) => setUploadTitle(event.target.value)}
              placeholder="Source title override (optional)"
              aria-label="PDF title override"
              maxLength={500}
            />
            <p className="hint" style={{ marginTop: -4 }}>
              The filename is used when no title is given.
            </p>

            <div className="divider-label">
              <span>or import a URL</span>
            </div>

            <form
              className="stack-sm"
              onSubmit={(event) => {
                event.preventDefault();
                setImportError(null);
                if (!/^https?:\/\//i.test(importUrl.trim())) {
                  setImportError('Enter a full http(s) URL.');
                  return;
                }
                urlMutation.mutate();
              }}
            >
              <div className="search-input">
                <LinkIcon size={15} />
                <input
                  className="input"
                  value={importUrl}
                  onChange={(event) => setImportUrl(event.target.value)}
                  placeholder="https://example.org/article"
                  aria-label="URL to import"
                  maxLength={2000}
                />
              </div>
              <input
                className="input"
                value={importTitle}
                onChange={(event) => setImportTitle(event.target.value)}
                placeholder="Title override (optional)"
                aria-label="Imported title override"
                maxLength={500}
              />
              <Button type="submit" loading={urlMutation.isPending} block>
                {urlMutation.isPending ? 'Fetching and indexing…' : 'Import web page'}
              </Button>
            </form>

            {importError ? <Callout tone="danger">{importError}</Callout> : null}
            {lastImport ? (
              <Callout tone={lastImport.ingest.warnings.length ? 'warning' : 'success'}>
                <strong>{lastImport.source.title}</strong>
                <div className="small">
                  {lastImport.ingest.chunkCount} passages
                  {lastImport.ingest.pageCount
                    ? ` · ${lastImport.ingest.pageCount} pages`
                    : ''}
                  {lastImport.ingest.embeddingModel
                    ? ` · embeddings: ${lastImport.ingest.embeddingModel}`
                    : ' · FTS only'}
                </div>
                {lastImport.ingest.warnings.map((warning) => (
                  <div key={warning} className="small">
                    {warning}
                  </div>
                ))}
              </Callout>
            ) : (
              <div className="inset small muted">
                PDF text and page numbers are extracted with PyMuPDF. Web imports strip navigation
                and store the readable article body.
              </div>
            )}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Find sources</h2>
              <p className="panel-subtitle">
                Search OpenAlex, Crossref, Semantic Scholar and arXiv together.
              </p>
            </div>
          </div>
          <div className="panel-body stack-sm">
            <form
              className="stack-sm"
              onSubmit={(event) => {
                event.preventDefault();
                searchMutation.mutate();
              }}
            >
              <div className="search-input">
                <SearchIcon size={16} />
                <input
                  className="input"
                  placeholder="e.g. sleep deprivation memory consolidation"
                  value={searchTerm}
                  onChange={(event) => setSearchTerm(event.target.value)}
                  maxLength={500}
                  aria-label="Search scholarly sources"
                />
              </div>

              <div className="row" style={{ gap: 8 }}>
                <select
                  className="select"
                  style={{ width: 120, flex: 'none' }}
                  value={limit}
                  onChange={(event) => setLimit(Number(event.target.value))}
                  aria-label="Results per search"
                >
                  {[5, 10, 15, 25, 50].map((value) => (
                    <option key={value} value={value}>
                      {value} results
                    </option>
                  ))}
                </select>
                <Button
                  type="submit"
                  variant="primary"
                  block
                  loading={searchMutation.isPending}
                  icon={<SearchIcon size={16} />}
                >
                  Search
                </Button>
              </div>

              <div>
                <div className="label" style={{ marginBottom: 7 }}>
                  Providers
                </div>
                <div className="provider-row">
                  {SEARCH_PROVIDERS.map((provider) => (
                    <button
                      key={provider}
                      type="button"
                      className="provider-toggle"
                      aria-pressed={providers.includes(provider)}
                      onClick={() => toggleProvider(provider)}
                    >
                      {providers.includes(provider) ? <CheckIcon size={12} /> : null}
                      {PROVIDER_LABELS[provider]}
                    </button>
                  ))}
                </div>
              </div>
            </form>

            {searchMutation.isError ? (
              <Callout tone="danger">
                {searchMutation.error instanceof ApiError
                  ? searchMutation.error.message
                  : 'Search failed.'}
              </Callout>
            ) : null}

            {searchMutation.data ? (
              <div style={{ marginTop: 4 }}>
                {searchMutation.data.warnings.length ? (
                  <div style={{ marginBottom: 12 }}>
                    <Callout tone="warning">
                      {searchMutation.data.warnings.map((warning) => (
                        <div key={`${warning.provider}-${warning.message}`}>
                          <strong>
                            {PROVIDER_LABELS[warning.provider as SearchProviderName] ??
                              warning.provider}
                            :
                          </strong>{' '}
                          {warning.message}
                        </div>
                      ))}
                    </Callout>
                  </div>
                ) : null}

                <div className="row-between" style={{ marginBottom: 4 }}>
                  <span className="small muted">
                    {results.length} result{results.length === 1 ? '' : 's'}
                  </span>
                  <span className="tiny muted truncate">for “{searchMutation.data.query}”</span>
                </div>

                {results.length === 0 ? (
                  <div className="inset small muted" style={{ marginTop: 8 }}>
                    No results. Try broader terms, or add a source manually.
                  </div>
                ) : (
                  <div className="search-results">
                    {results.map((result, index) => {
                      const added = isAdded(result);
                      const adding =
                        addMutation.isPending && addMutation.variables?.title === result.title;
                      return (
                        <div key={`${result.title}-${result.doi ?? index}`} className="search-result">
                          <div className="source-title">{result.title}</div>
                          <div className="source-meta">
                            <span>{authorList(result.authors)}</span>
                            {result.year ? <span>{result.year}</span> : null}
                            {result.venue ? <span className="truncate">{result.venue}</span> : null}
                            <span className="badge badge-outline">
                              {PROVIDER_LABELS[result.provider] ?? result.provider}
                            </span>
                          </div>
                          {result.abstract ? (
                            <div className="search-result-abstract">{result.abstract}</div>
                          ) : null}
                          <div className="search-result-actions">
                            <Button
                              size="sm"
                              variant={added ? 'secondary' : 'primary'}
                              disabled={added}
                              loading={adding}
                              icon={added ? <CheckIcon size={14} /> : <PlusIcon size={14} />}
                              onClick={() => addMutation.mutate(result)}
                            >
                              {added ? 'In library' : 'Add'}
                            </Button>
                            {result.doi ? (
                              <a
                                className="btn btn-ghost btn-sm"
                                href={`https://doi.org/${result.doi}`}
                                target="_blank"
                                rel="noreferrer"
                              >
                                DOI <ExternalLinkIcon size={13} />
                              </a>
                            ) : result.url ? (
                              <a
                                className="btn btn-ghost btn-sm"
                                href={result.url}
                                target="_blank"
                                rel="noreferrer"
                              >
                                Open <ExternalLinkIcon size={13} />
                              </a>
                            ) : null}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            ) : (
              <div className="inset small muted">
                Results include title, authors, year, venue, abstract and identifiers. Nothing is
                added until you choose it.
              </div>
            )}
          </div>
        </section>
      </aside>

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        title="Remove source?"
        description={
          <>
            <strong>{pendingDelete?.title}</strong> will be removed from this project together with
            its indexed full text. Existing debate transcripts and exports keep their citations.
          </>
        }
        confirmLabel="Remove source"
        destructive
        busy={removeMutation.isPending}
        onCancel={() => setPendingDelete(null)}
        onConfirm={() => {
          if (pendingDelete) removeMutation.mutate(pendingDelete);
        }}
      />

      <ManualSourceDialog
        open={manualOpen}
        onClose={() => setManualOpen(false)}
        busy={manualMutation.isPending}
        onSubmit={(input) => manualMutation.mutate(input)}
      />
    </div>
  );
}

function SourceItem({ source, onDelete }: { source: Source; onDelete: () => void }) {
  const Icon =
    source.sourceType === 'book' || source.sourceType === 'book_chapter'
      ? BookIcon
      : source.sourceType === 'webpage'
        ? GlobeIcon
        : FileTextIcon;

  const href = source.doi
    ? `https://doi.org/${source.doi}`
    : source.url
      ? source.url
      : null;

  return (
    <div className="source-item">
      <div className="source-type-icon">
        <Icon size={17} />
      </div>
      <div className="source-main">
        <div className="source-title-row">
          <div className="source-title">{source.title}</div>
          {source.hasFullText ? (
            <Badge tone="success">
              Indexed · {source.chunkCount} passage{source.chunkCount === 1 ? '' : 's'}
            </Badge>
          ) : (
            <Badge tone="outline">Metadata only</Badge>
          )}
        </div>
        <div className="source-meta">
          <span>{authorList(source.authors)}</span>
          {source.year ? <span>{source.year}</span> : null}
          {source.venue ? <span>{source.venue}</span> : null}
          <span className="badge badge-outline">{SOURCE_TYPE_LABELS[source.sourceType]}</span>
        </div>
        {source.abstract ? <div className="source-abstract">{source.abstract}</div> : null}
      </div>
      <div className="source-actions">
        {href ? (
          <a
            className="btn btn-ghost btn-icon"
            href={href}
            target="_blank"
            rel="noreferrer"
            aria-label={`Open ${source.title}`}
            title="Open source"
          >
            <ExternalLinkIcon size={16} />
          </a>
        ) : null}
        <IconButton
          label={`Remove ${source.title}`}
          variant="danger-ghost"
          onClick={onDelete}
        >
          <TrashIcon size={16} />
        </IconButton>
      </div>
    </div>
  );
}

function parseAuthors(raw: string) {
  return raw
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const comma = line.indexOf(',');
      if (comma > 0) {
        return {
          family: line.slice(0, comma).trim(),
          given: line.slice(comma + 1).trim() || undefined,
        };
      }
      const parts = line.split(/\s+/);
      const family = parts.pop() ?? line;
      return { family, given: parts.join(' ') || undefined };
    })
    .filter((author) => author.family.length > 0);
}

function ManualSourceDialog({
  open,
  onClose,
  busy,
  onSubmit,
}: {
  open: boolean;
  onClose: () => void;
  busy: boolean;
  onSubmit: (input: ManualSourceInput) => void;
}) {
  const [title, setTitle] = useState('');
  const [authors, setAuthors] = useState('');
  const [year, setYear] = useState('');
  const [sourceType, setSourceType] = useState<SourceType>('journal_article');
  const [venue, setVenue] = useState('');
  const [doi, setDoi] = useState('');
  const [url, setUrl] = useState('');
  const [abstract, setAbstract] = useState('');
  const [error, setError] = useState<string | null>(null);

  function reset() {
    setTitle('');
    setAuthors('');
    setYear('');
    setSourceType('journal_article');
    setVenue('');
    setDoi('');
    setUrl('');
    setAbstract('');
    setError(null);
  }

  function close() {
    if (busy) return;
    reset();
    onClose();
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!title.trim()) {
      setError('A title is required.');
      return;
    }
    if (url.trim() && !/^https?:\/\//i.test(url.trim())) {
      setError('URLs must start with http:// or https://');
      return;
    }
    const parsedYear = year.trim() ? Number(year) : null;
    if (
      parsedYear !== null &&
      (!Number.isInteger(parsedYear) || parsedYear < 1000 || parsedYear > 2100)
    ) {
      setError('Year must be a whole number between 1000 and 2100.');
      return;
    }
    onSubmit({
      title: title.trim(),
      authors: parseAuthors(authors),
      year: parsedYear,
      doi: doi.trim() || null,
      url: url.trim() || null,
      venue: venue.trim() || null,
      abstract: abstract.trim() || null,
      sourceType,
      provider: 'manual',
      extra: {},
    });
    reset();
  }

  return (
    <Dialog
      open={open}
      onClose={close}
      wide
      title="Add a source manually"
      description="Useful for books, reports and pages that scholarly indexes miss."
      footer={
        <>
          <Button onClick={close} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="manual-source-form" variant="primary" loading={busy}>
            Add to library
          </Button>
        </>
      }
    >
      <form id="manual-source-form" className="stack" onSubmit={submit}>
        {error ? <Callout tone="danger">{error}</Callout> : null}
        <Field label="Title" htmlFor="manual-title">
          <input
            id="manual-title"
            className="input"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            maxLength={500}
            required
          />
        </Field>
        <Field
          label="Authors"
          htmlFor="manual-authors"
          optional
          hint="One per line. “Smith, Jane” or “Jane Smith”. Family name comes first when using a comma."
        >
          <textarea
            id="manual-authors"
            className="textarea"
            style={{ minHeight: 74 }}
            value={authors}
            onChange={(event) => setAuthors(event.target.value)}
            placeholder={'Smith, Jane\nJones, Ahmed'}
          />
        </Field>
        <div className="form-grid">
          <Field label="Year" htmlFor="manual-year" optional>
            <input
              id="manual-year"
              className="input"
              type="number"
              min={1000}
              max={2100}
              value={year}
              onChange={(event) => setYear(event.target.value)}
            />
          </Field>
          <Field label="Type" htmlFor="manual-type">
            <select
              id="manual-type"
              className="select"
              value={sourceType}
              onChange={(event) => setSourceType(event.target.value as SourceType)}
            >
              {SOURCE_TYPES.map((value) => (
                <option key={value} value={value}>
                  {SOURCE_TYPE_LABELS[value]}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <Field label="Venue or publisher" htmlFor="manual-venue" optional>
          <input
            id="manual-venue"
            className="input"
            value={venue}
            onChange={(event) => setVenue(event.target.value)}
            placeholder="Journal, book or publisher"
            maxLength={300}
          />
        </Field>
        <div className="form-grid">
          <Field label="DOI" htmlFor="manual-doi" optional>
            <input
              id="manual-doi"
              className="input"
              value={doi}
              onChange={(event) => setDoi(event.target.value)}
              placeholder="10.1000/xyz123"
              maxLength={300}
            />
          </Field>
          <Field label="URL" htmlFor="manual-url" optional>
            <input
              id="manual-url"
              className="input"
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              placeholder="https://…"
              maxLength={1000}
            />
          </Field>
        </div>
        <Field label="Abstract or notes" htmlFor="manual-abstract" optional>
          <textarea
            id="manual-abstract"
            className="textarea"
            value={abstract}
            onChange={(event) => setAbstract(event.target.value)}
            maxLength={20000}
          />
        </Field>
      </form>
    </Dialog>
  );
}
