import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowRightIcon,
  FileTextIcon,
  LibraryIcon,
  QuoteIcon,
  SearchIcon,
  UploadIcon,
} from '../components/icons';
import { PageHeader, StatCard } from '../components/page';
import { Badge, Button, EmptyState, Field, LoadingPanel } from '../components/ui';
import { ApiError } from '../lib/api';
import { libraryApi } from '../lib/endpoints';
import { formatDate, formatRelative } from '../lib/format';
import type { RecallResponse } from '../lib/types';

export function LibraryPage() {
  const [query, setQuery] = useState('');
  const [submitted, setSubmitted] = useState('');
  const [error, setError] = useState<string | null>(null);

  const stats = useQuery({
    queryKey: ['library', 'stats'],
    queryFn: libraryApi.stats,
  });

  const documents = useQuery({
    queryKey: ['library', 'documents'],
    queryFn: () => libraryApi.documents({ limit: 100 }),
  });

  const recall = useQuery<RecallResponse>({
    queryKey: ['recall', submitted],
    queryFn: () => libraryApi.recall(submitted, 20),
    enabled: submitted.length >= 2,
  });

  function search(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (query.trim().length < 2) {
      setError('Enter at least two characters.');
      return;
    }
    setError(null);
    setSubmitted(query.trim());
  }

  return (
    <div className="stack">
      <PageHeader
        eyebrow={
          <>
            <span className="live-dot" aria-hidden /> Local index
          </>
        }
        title="One library for every project."
        description="Full-text search runs against the SQLite FTS index on this machine. Nothing is uploaded, and retrieval never crosses into another person's data."
        actions={
          <Link to="/" className="btn btn-secondary">
            <LibraryIcon size={16} /> Browse projects
          </Link>
        }
      />

      <div className="stat-grid">
        <StatCard value={stats.data?.projects ?? '—'} label="Projects" />
        <StatCard value={stats.data?.sources ?? '—'} label="Sources" />
        <StatCard value={stats.data?.documents ?? '—'} label="Indexed documents" />
        <StatCard value={stats.data?.chunks ?? '—'} label="Searchable passages" />
      </div>

      <div className="library-layout">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Recall across projects</h2>
              <p className="panel-subtitle">
                Keyword search over every indexed passage. Scores come from SQLite bm25.
              </p>
            </div>
            <QuoteIcon size={20} className="panel-head-icon" />
          </div>
          <div className="panel-body stack-sm">
            <form className="recall-form" onSubmit={search}>
              <div className="search-input search-input-lg">
                <SearchIcon size={17} />
                <input
                  className="input"
                  value={query}
                  onChange={(event) => {
                    setQuery(event.target.value);
                    setError(null);
                  }}
                  placeholder="e.g. sleep restriction memory consolidation"
                  aria-label="Search indexed passages"
                  maxLength={300}
                />
              </div>
              <Button type="submit" variant="primary" loading={recall.isFetching}>
                Recall
              </Button>
            </form>
            {error ? <p className="error-text">{error}</p> : null}

            {submitted && recall.isPending ? (
              <LoadingPanel label="Searching local passages…" height={150} />
            ) : submitted && recall.isError ? (
              <EmptyState
                title="Recall failed"
                description={
                  recall.error instanceof ApiError
                    ? recall.error.message
                    : 'Try a different phrase.'
                }
              />
            ) : submitted && recall.data ? (
              recall.data.items.length === 0 ? (
                <EmptyState
                  icon={<SearchIcon size={20} />}
                  title="No passages matched"
                  description="Try broader keywords, or ingest a PDF or web page into a project first."
                />
              ) : (
                <div className="recall-results">
                  {recall.data.items.map((item) => (
                    <article
                      key={`${item.documentId}-${item.page ?? 'na'}-${item.text.slice(0, 24)}`}
                      className="recall-result"
                    >
                      <div className="recall-result-head">
                        <Badge tone="outline">score {item.score.toFixed(3)}</Badge>
                        <Link to={`/projects/${item.projectId}?tab=ask`} className="tiny">
                          {item.projectTitle}
                        </Link>
                        {item.page ? <span className="tiny muted">p. {item.page}</span> : null}
                      </div>
                      <p>{item.text}</p>
                      <div className="recall-result-foot">
                        <span className="tiny muted truncate">
                          {item.filename ?? 'Imported source'}
                        </span>
                        <Link
                          to={`/projects/${item.projectId}?tab=ask`}
                          className="btn btn-ghost btn-sm"
                        >
                          Ask about this project <ArrowRightIcon size={13} />
                        </Link>
                      </div>
                    </article>
                  ))}
                </div>
              )
            ) : (
              <div className="inset small muted">
                Search the full text of every PDF and web page you have imported. Results link back
                to the project where the passage lives.
              </div>
            )}
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Indexed documents</h2>
              <p className="panel-subtitle">
                {documents.data ? `${documents.data.total} document${documents.data.total === 1 ? '' : 's'}` : 'Loading'}
              </p>
            </div>
            <FileTextIcon size={20} className="panel-head-icon" />
          </div>

          {documents.isPending ? (
            <LoadingPanel label="Loading documents…" />
          ) : documents.isError ? (
            <EmptyState
              title="Could not load documents"
              description={
                documents.error instanceof ApiError
                  ? documents.error.message
                  : 'The local service may still be starting.'
              }
              action={
                <Button size="sm" onClick={() => void documents.refetch()}>
                  Try again
                </Button>
              }
            />
          ) : documents.data.items.length === 0 ? (
            <EmptyState
              icon={<UploadIcon size={21} />}
              title="No indexed documents yet"
              description="Open a project and upload a PDF or import a web page. Extracted text and page numbers appear here."
            />
          ) : (
            <div className="document-list">
              {documents.data.items.map((document) => (
                <div key={document.id} className="document-row">
                  <span className="document-icon">
                    <FileTextIcon size={17} />
                  </span>
                  <div className="document-main">
                    <div className="document-title">
                      {document.filename ?? document.sourceTitle}
                    </div>
                    <div className="source-meta">
                      <Link to={`/projects/${document.projectId}`} className="tiny">
                        {document.projectTitle}
                      </Link>
                      {document.pageCount ? <span>{document.pageCount} pages</span> : null}
                      <span>{document.chunkCount} passages</span>
                      <span>{formatDate(document.createdAt)}</span>
                    </div>
                  </div>
                  <span className="tiny muted">{formatRelative(document.createdAt)}</span>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      <Field
        label="Where is the data?"
        hint="The desktop shell passes an OS app-data directory to the Python sidecar. The SQLite database, extracted text and encrypted API keys live there; the repository's data/ folder is only used when you run the backend manually."
      >
        <div className="inset small muted">
          No telemetry, no cloud sync, no account. Export a project any time to take your work with
          you.
        </div>
      </Field>
    </div>
  );
}
