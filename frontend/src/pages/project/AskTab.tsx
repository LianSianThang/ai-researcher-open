import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery } from '@tanstack/react-query';
import {
  BookIcon,
  QuoteIcon,
  SearchIcon,
  SparklesIcon,
} from '../../components/icons';
import { useToast } from '../../components/toast';
import {
  Badge,
  Button,
  Callout,
  EmptyState,
  Field,
  LoadingPanel,
} from '../../components/ui';
import { ApiError } from '../../lib/api';
import { sourceApi } from '../../lib/endpoints';
import { formatDate } from '../../lib/format';
import type { AskResponse, Project } from '../../lib/types';

export function AskTab({ project }: { project: Project }) {
  const { toast } = useToast();
  const [question, setQuestion] = useState(project.researchQuestion ?? '');
  const [topK, setTopK] = useState(8);

  const sources = useQuery({
    queryKey: ['sources', project.id],
    queryFn: () => sourceApi.list(project.id, { limit: 100 }),
  });

  const indexed = (sources.data?.items ?? []).filter((source) => source.hasFullText);

  const askMutation = useMutation({
    mutationFn: () => {
      if (!question.trim()) throw new Error('Enter a question first.');
      return sourceApi.ask(project.id, {
        question: question.trim(),
        topK,
      });
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'The question could not be answered.', 'error');
    },
  });

  return (
    <div className="ask-layout">
      <section className="panel ask-panel">
        <div className="panel-head">
          <div>
            <h2>Ask this project</h2>
            <p className="panel-subtitle">
              Retrieval runs locally; a configured model writes the synthesis. Without a model you
              still get an extractive answer built from the strongest passages.
            </p>
          </div>
          <Badge tone={indexed.length ? 'success' : 'warning'} dot>
            {indexed.length} indexed source{indexed.length === 1 ? '' : 's'}
          </Badge>
        </div>
        <div className="panel-body stack">
          <form
            className="stack"
            onSubmit={(event: FormEvent<HTMLFormElement>) => {
              event.preventDefault();
              askMutation.mutate();
            }}
          >
            <Field
              label="Question"
              htmlFor="ask-question"
              hint="Answers cite only sources saved in this project."
            >
              <textarea
                id="ask-question"
                className="textarea textarea-lg"
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
                placeholder="What does the evidence say about sleep duration and GPA?"
                maxLength={2000}
              />
            </Field>
            <div className="ask-controls">
              <Field label="Passages to retrieve" htmlFor="ask-topk">
                <select
                  id="ask-topk"
                  className="select select-compact"
                  value={topK}
                  onChange={(event) => setTopK(Number(event.target.value))}
                >
                  {[3, 5, 8, 12, 20].map((value) => (
                    <option key={value} value={value}>
                      {value} passages
                    </option>
                  ))}
                </select>
              </Field>
              <Button
                type="submit"
                variant="primary"
                icon={<SparklesIcon size={16} />}
                loading={askMutation.isPending}
              >
                Ask
              </Button>
            </div>
          </form>

          {indexed.length === 0 ? (
            <Callout tone="warning" title="No full text indexed yet">
              Answers work best after uploading PDFs or importing articles.{' '}
              <Link to={`/projects/${project.id}?tab=sources`}>Add full text</Link> to this project
              first.
            </Callout>
          ) : null}

          {askMutation.isPending ? (
            <LoadingPanel label="Retrieving passages and drafting an answer…" height={220} />
          ) : askMutation.isError ? (
            <EmptyState
              title="Could not answer that"
              description={
                askMutation.error instanceof ApiError
                  ? askMutation.error.message
                  : 'Try a shorter or more specific question.'
              }
            />
          ) : askMutation.data ? (
            <AnswerView result={askMutation.data} />
          ) : (
            <EmptyState
              icon={<SearchIcon size={22} />}
              title="Ask a question about this project"
              description="The retriever searches only the project's own documents, then cites the sources it used. Nothing is sent anywhere unless you have configured a model provider."
            />
          )}
        </div>
      </section>

      <aside className="stack">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h2>Indexed sources</h2>
              <p className="panel-subtitle">Full text available to retrieval.</p>
            </div>
            <BookIcon size={20} className="panel-head-icon" />
          </div>
          {sources.isPending ? (
            <LoadingPanel label="Checking the index…" height={140} />
          ) : indexed.length === 0 ? (
            <EmptyState
              icon={<BookIcon size={20} />}
              title="Metadata only"
              description="Saved references can be cited, but full-text answers need PDFs or web imports."
            />
          ) : (
            <div className="indexed-list">
              {indexed.map((source) => (
                <div key={source.id} className="indexed-item">
                  <div className="source-title">{source.title}</div>
                  <div className="source-meta">
                    <span>{source.chunkCount} passages</span>
                    {source.year ? <span>{source.year}</span> : null}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        <Callout tone="neutral" title="Local by design">
          <span className="small muted">
            The document text is read from the local SQLite database. When a model is configured,
            only the retrieved passages and your question are sent to that provider.
          </span>
        </Callout>
      </aside>
    </div>
  );
}

function AnswerView({ result }: { result: AskResponse }) {
  return (
    <div className="answer-stack">
      <div className="answer-toolbar">
        <Badge tone={result.mode === 'llm' ? 'primary' : 'outline'}>
          {result.mode === 'llm' ? 'Model synthesis' : 'Extractive answer'}
        </Badge>
        <Badge tone={result.grounded ? 'success' : 'warning'} dot>
          {result.grounded ? 'Grounded in sources' : 'Weak grounding'}
        </Badge>
        <span className="tiny muted">{formatDate(new Date().toISOString())}</span>
      </div>

      {result.warnings.map((warning) => (
        <Callout key={warning} tone="warning">
          {warning}
        </Callout>
      ))}

      <article className="answer-card">
        <div className="answer-mark" aria-hidden>
          <QuoteIcon size={18} />
        </div>
        <div className="answer-text">{result.answer}</div>
      </article>

      {result.citations.length ? (
        <section className="answer-section">
          <h3>References used</h3>
          <ol className="citation-list">
            {result.citations.map((citation) => (
              <li key={`${citation.marker}-${citation.sourceId}`}>
                <div className="citation-head">
                  <span className="citation-marker">{citation.marker}</span>
                  <strong>{citation.title}</strong>
                  {citation.page ? <span className="tiny muted">p. {citation.page}</span> : null}
                </div>
                <p className="citation-reference">{citation.reference}</p>
              </li>
            ))}
          </ol>
        </section>
      ) : null}

      {result.passages.length ? (
        <details className="answer-section passages">
          <summary>
            Retrieved passages <span className="badge badge-outline">{result.passages.length}</span>
          </summary>
          <div className="passage-list">
            {result.passages.map((passage, index) => (
              <div key={`${passage.sourceId}-${index}`} className="passage">
                <div className="passage-head">
                  <strong>{passage.sourceTitle}</strong>
                  {passage.page ? <span className="tiny muted">p. {passage.page}</span> : null}
                  <span className="tiny muted">score {passage.score.toFixed(3)}</span>
                </div>
                <p>{passage.text}</p>
              </div>
            ))}
          </div>
        </details>
      ) : null}
    </div>
  );
}
