import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { useToast } from '../../components/toast';
import {
  AlertIcon,
  CheckIcon,
  ClockIcon,
  PlusIcon,
  QuoteIcon,
  ScaleIcon,
  SparklesIcon,
  TrashIcon,
} from '../../components/icons';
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
  Spinner,
  StatusBadge,
} from '../../components/ui';
import { ApiError } from '../../lib/api';
import { debateApi } from '../../lib/endpoints';
import { formatDateTime, formatRelative } from '../../lib/format';
import {
  confidencePercent,
  VERDICT_LABELS,
  VERDICT_TONES,
} from '../../lib/labels';
import type {
  DebateCitation,
  DebateDetail,
  DebateListItem,
  DebateVerdict,
  Project,
} from '../../lib/types';

const ACTIVE_STATUSES = new Set(['queued', 'running']);

export function DebatesTab({ project }: { project: Project }) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [selected, setSelected] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [question, setQuestion] = useState(project.researchQuestion ?? '');
  const [createError, setCreateError] = useState<string | null>(null);
  const [pendingDelete, setPendingDelete] = useState<DebateListItem | null>(null);

  const debatesQuery = useQuery({
    queryKey: ['debates', project.id],
    queryFn: () => debateApi.list(project.id, { limit: 50 }),
    refetchInterval: (query) =>
      query.state.data?.items.some((item) => ACTIVE_STATUSES.has(item.status)) ? 4000 : false,
  });

  const debates = debatesQuery.data?.items ?? [];
  const activeId = selected ?? debates[0]?.id ?? null;

  const detailQuery = useQuery({
    queryKey: ['debate', activeId],
    queryFn: () => debateApi.get(activeId!),
    enabled: Boolean(activeId),
    refetchInterval: (query) =>
      query.state.data && ACTIVE_STATUSES.has(query.state.data.status) ? 2500 : false,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      debateApi.create(project.id, { question: question.trim() || null }),
    onSuccess: (response) => {
      setCreating(false);
      setSelected(response.runId);
      setCreateError(null);
      toast('Debate queued — agents are deliberating.', 'success');
      for (const warning of response.warnings) toast(warning, 'info');
      void queryClient.invalidateQueries({ queryKey: ['debates', project.id] });
      void queryClient.invalidateQueries({ queryKey: ['debate'] });
      void queryClient.invalidateQueries({ queryKey: ['project', project.id] });
    },
    onError: (error) => {
      setCreateError(
        error instanceof ApiError ? error.message : 'Could not start the debate.',
      );
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (debate: DebateListItem) => debateApi.remove(debate.id),
    onSuccess: (_data, debate) => {
      toast('Debate deleted', 'success');
      setPendingDelete(null);
      if (activeId === debate.id) setSelected(null);
      void queryClient.invalidateQueries({ queryKey: ['debates', project.id] });
      void queryClient.invalidateQueries({ queryKey: ['project', project.id] });
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'Could not delete the debate.', 'error');
    },
  });

  function openCreate() {
    setQuestion(project.researchQuestion ?? project.title);
    setCreateError(null);
    setCreating(true);
  }

  function submitCreate(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setCreateError(null);
    if (!question.trim() && !project.researchQuestion && !project.title) {
      setCreateError('Enter the question the agents should debate.');
      return;
    }
    createMutation.mutate();
  }

  if (debatesQuery.isPending) {
    return (
      <div className="panel">
        <LoadingPanel label="Loading debates…" />
      </div>
    );
  }

  if (debatesQuery.isError) {
    return (
      <div className="panel">
        <EmptyState
          title="Debates could not be loaded"
          description={
            debatesQuery.error instanceof ApiError
              ? debatesQuery.error.message
              : 'Try refreshing the page.'
          }
          action={<Button onClick={() => void debatesQuery.refetch()}>Try again</Button>}
        />
      </div>
    );
  }

  if (!debates.length) {
    return (
      <>
        <div className="panel">
          <EmptyState
            icon={<ScaleIcon size={22} />}
            title="Run your first multi-agent debate"
            description={
              project.sourceCount === 0
                ? 'Add sources first so every agent has evidence to argue from.'
                : `The agents will argue across ${project.settings.debateRounds} round${project.settings.debateRounds === 1 ? '' : 's'} and return a structured verdict with agreements, disagreements and evidence gaps.`
            }
            action={
              <div className="row-wrap" style={{ justifyContent: 'center' }}>
                {project.sourceCount === 0 ? (
                  <span className="small muted">
                    Use the Sources tab to build the library first.
                  </span>
                ) : (
                  <Button variant="primary" icon={<PlusIcon size={17} />} onClick={openCreate}>
                    New debate
                  </Button>
                )}
              </div>
            }
          />
        </div>
        <div className="grid-3" style={{ marginTop: 22 }}>
          <div className="card card-pad">
            <Badge tone="primary">1 · Evidence</Badge>
            <h3 style={{ marginTop: 10 }}>Grounded in your library</h3>
            <p className="small muted" style={{ marginTop: 5 }}>
              Agents receive the project’s sources with internal markers, and every surviving claim
              is converted to a Harvard citation.
            </p>
          </div>
          <div className="card card-pad">
            <Badge tone="primary">2 · Debate</Badge>
            <h3 style={{ marginTop: 10 }}>Adversarial, multi-round</h3>
            <p className="small muted" style={{ marginTop: 5 }}>
              {project.settings.debaterCount} agents with distinct briefs critique each other’s
              evidence across {project.settings.debateRounds} round
              {project.settings.debateRounds === 1 ? '' : 's'}.
            </p>
          </div>
          <div className="card card-pad">
            <Badge tone="primary">3 · Verdict</Badge>
            <h3 style={{ marginTop: 10 }}>Separates confidence from consensus</h3>
            <p className="small muted" style={{ marginTop: 5 }}>
              The final verdict reports support, confidence, dissent and what evidence would change
              the conclusion.
            </p>
          </div>
        </div>
        <NewDebateDialog
          open={creating}
          onClose={() => setCreating(false)}
          onSubmit={submitCreate}
          busy={createMutation.isPending}
          error={createError}
          question={question}
          setQuestion={setQuestion}
          project={project}
        />
      </>
    );
  }

  return (
    <>
      <div className="workspace">
        <div>
          {detailQuery.isPending ? (
            <div className="panel">
              <LoadingPanel label="Loading transcript…" />
            </div>
          ) : detailQuery.isError || !detailQuery.data ? (
            <div className="panel">
              <EmptyState
                icon={<AlertIcon size={22} />}
                title="Transcript unavailable"
                description={
                  detailQuery.error instanceof ApiError
                    ? detailQuery.error.message
                    : 'Select another run or try again.'
                }
              />
            </div>
          ) : (
            <DebateDetailPane
              debate={detailQuery.data}
              onDelete={() => {
                const listItem = debates.find((item) => item.id === detailQuery.data?.id);
                if (listItem) setPendingDelete(listItem);
              }}
            />
          )}
        </div>

        <aside>
          <section className="panel">
            <div className="panel-head">
              <div>
                <h2>Debate runs</h2>
                <p className="panel-subtitle">
                  {debates.length} run{debates.length === 1 ? '' : 's'} in this project
                </p>
              </div>
              <Button
                size="sm"
                variant="primary"
                icon={<PlusIcon size={15} />}
                onClick={openCreate}
              >
                New
              </Button>
            </div>
            <div className="debate-list">
              {debates.map((debate) => (
                <button
                  key={debate.id}
                  type="button"
                  className="debate-list-item"
                  aria-current={activeId === debate.id}
                  onClick={() => setSelected(debate.id)}
                >
                  <span
                    className="dot"
                    style={{
                      color:
                        debate.status === 'completed'
                          ? 'var(--success)'
                          : debate.status === 'failed'
                            ? 'var(--danger)'
                            : debate.status === 'running'
                              ? 'var(--primary)'
                              : 'var(--faint)',
                      flex: 'none',
                    }}
                  />
                  <span className="debate-list-q">{debate.question}</span>
                  <span className="debate-list-date">{formatRelative(debate.createdAt)}</span>
                </button>
              ))}
            </div>
          </section>

          <div className="inset" style={{ marginTop: 18 }}>
            <div className="row" style={{ alignItems: 'flex-start', gap: 10 }}>
              <SparklesIcon size={16} style={{ color: 'var(--primary)', flex: 'none', marginTop: 2 }} />
              <div>
                <div style={{ fontSize: 13, fontWeight: 600 }}>Run settings</div>
                <div className="small muted" style={{ marginTop: 2 }}>
                  {project.settings.debaterCount} agents · {project.settings.debateRounds} round
                  {project.settings.debateRounds === 1 ? '' : 's'} · min{' '}
                  {project.settings.minSources} sources
                </div>
                <Link
                  to={`/projects/${project.id}?tab=settings`}
                  className="small"
                  style={{ display: 'inline-block', marginTop: 8 }}
                >
                  Adjust debate settings
                </Link>
              </div>
            </div>
          </div>
        </aside>
      </div>

      <NewDebateDialog
        open={creating}
        onClose={() => setCreating(false)}
        onSubmit={submitCreate}
        busy={createMutation.isPending}
        error={createError}
        question={question}
        setQuestion={setQuestion}
        project={project}
      />

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        title="Delete this debate?"
        description="The transcript and verdict will be permanently removed. Sources and exports are not affected."
        confirmLabel="Delete debate"
        destructive
        busy={deleteMutation.isPending}
        onCancel={() => setPendingDelete(null)}
        onConfirm={() => {
          if (pendingDelete) deleteMutation.mutate(pendingDelete);
        }}
      />
    </>
  );
}

function DebateDetailPane({
  debate,
  onDelete,
}: {
  debate: DebateDetail;
  onDelete: () => void;
}) {
  const rounds = Array.from(
    debate.messages.reduce((map, message) => {
      const list = map.get(message.round) ?? [];
      list.push(message);
      map.set(message.round, list);
      return map;
    }, new Map<number, typeof debate.messages>()),
  ).sort(([a], [b]) => a - b);

  const isActive = ACTIVE_STATUSES.has(debate.status);

  return (
    <section className="panel">
      <div className="panel-head" style={{ alignItems: 'flex-start' }}>
        <div style={{ minWidth: 0 }}>
          <div className="row-wrap" style={{ marginBottom: 6 }}>
            <StatusBadge status={debate.status} />
            <span className="tiny muted">
              Started {formatDateTime(debate.startedAt ?? debate.createdAt)}
            </span>
            {debate.completedAt ? (
              <span className="tiny muted">· Finished {formatRelative(debate.completedAt)}</span>
            ) : null}
          </div>
          <h2 style={{ fontSize: 20, lineHeight: 1.3 }}>{debate.question}</h2>
          <p className="panel-subtitle">
            {debate.messages.length} contribution{debate.messages.length === 1 ? '' : 's'} ·{' '}
            {debate.config.debaterCount} agents · {debate.config.debateRounds} round
            {debate.config.debateRounds === 1 ? '' : 's'}
          </p>
        </div>
        <IconButton label="Delete debate" variant="danger-ghost" onClick={onDelete}>
          <TrashIcon size={16} />
        </IconButton>
      </div>

      {isActive ? (
        <div className="panel-body">
          <Callout
            tone="info"
            title={debate.status === 'queued' ? 'Debate queued' : 'Agents are deliberating'}
          >
            <div className="row" style={{ gap: 8 }}>
              <Spinner />
              <span>
                This can take a few minutes. The transcript refreshes automatically; you can leave
                the page and come back.
              </span>
            </div>
          </Callout>
        </div>
      ) : null}

      {debate.status === 'failed' ? (
        <div className="panel-body">
          <Callout tone="danger" title="Debate failed">
            {debate.error ?? debate.job?.error ?? 'The model provider returned an error.'}
          </Callout>
        </div>
      ) : null}

      {debate.verdict ? (
        <div className="panel-body">
          <VerdictCard verdict={debate.verdict} />
        </div>
      ) : null}

      {debate.messages.length ? (
        <div className="transcript">
          {rounds.map(([round, messages]) => (
            <div className="round-block" key={round}>
              <div className="round-label">Round {round}</div>
              {messages.map((message) => (
                <article className="message" key={message.id}>
                  <div className="message-avatar" aria-hidden>
                    A{message.agentIndex + 1}
                  </div>
                  <div className="message-body">
                    <div className="message-role">
                      {message.role}
                      <span className="badge">Agent {message.agentIndex + 1}</span>
                    </div>
                    <div className="message-content">{message.content}</div>
                    {message.citations.length ? (
                      <div className="citation-row">
                        {message.citations.map((citation) => (
                          <CitationChip
                            key={`${message.id}-${citation.marker}`}
                            citation={citation}
                          />
                        ))}
                      </div>
                    ) : null}
                  </div>
                </article>
              ))}
            </div>
          ))}
        </div>
      ) : !isActive && debate.status !== 'failed' ? (
        <div className="panel-body">
          <Callout tone="warning">
            No messages were recorded. The model may have refused or returned an empty response —
            check the provider configuration and try again.
          </Callout>
        </div>
      ) : null}
    </section>
  );
}

function VerdictCard({ verdict }: { verdict: DebateVerdict }) {
  const percent = confidencePercent(verdict);
  return (
    <div className="verdict">
      <div className="verdict-head">
        <div>
          <div className="tiny muted" style={{ marginBottom: 4, textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 700 }}>
            Verdict
          </div>
          <div className="verdict-label">{VERDICT_LABELS[verdict.verdict]}</div>
          <div style={{ marginTop: 8 }}>
            <Badge tone={VERDICT_TONES[verdict.verdict]}>
              Confidence {percent}%
            </Badge>
          </div>
        </div>
        <div className="confidence" aria-label={`Confidence ${percent}%`}>
          <div className="row-between tiny muted">
            <span>Confidence</span>
            <span>{percent}%</span>
          </div>
          <div className="confidence-bar">
            <div className="confidence-fill" style={{ width: `${percent}%` }} />
          </div>
        </div>
      </div>

      <p className="verdict-summary">{verdict.summary}</p>

      <div className="verdict-grid">
        <div>
          <h4>Where the agents agree</h4>
          {verdict.agreements.length ? (
            <ul>
              {verdict.agreements.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="small muted">No stable agreement emerged.</p>
          )}
        </div>
        <div>
          <h4>Where they disagree</h4>
          {verdict.disagreements.length ? (
            <ul>
              {verdict.disagreements.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="small muted">No substantive disagreement recorded.</p>
          )}
        </div>
        <div>
          <h4>Evidence gaps</h4>
          {verdict.evidenceGaps.length ? (
            <ul>
              {verdict.evidenceGaps.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="small muted">No major gaps identified.</p>
          )}
        </div>
        <div>
          <h4>What would change the verdict</h4>
          {verdict.whatWouldChange.length ? (
            <ul>
              {verdict.whatWouldChange.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          ) : (
            <p className="small muted">No change conditions given.</p>
          )}
        </div>
      </div>

      {verdict.dissent ? (
        <div style={{ marginTop: 18, paddingTop: 16, borderTop: '1px solid var(--line)' }}>
          <h4
            style={{
              fontFamily: 'var(--font-sans)',
              fontSize: 11.5,
              letterSpacing: '0.07em',
              textTransform: 'uppercase',
              color: 'var(--muted)',
              marginBottom: 5,
            }}
          >
            Dissent
          </h4>
          <p className="small" style={{ color: 'var(--ink-soft)', lineHeight: 1.6 }}>
            {verdict.dissent}
          </p>
        </div>
      ) : null}
    </div>
  );
}

function CitationChip({ citation }: { citation: DebateCitation }) {
  const label = citation.title ?? citation.reference ?? citation.marker;
  const short = label.length > 58 ? `${label.slice(0, 55)}…` : label;
  return (
    <span className="citation-chip" title={citation.reference ?? undefined}>
      <QuoteIcon size={11} />
      {short}
      {citation.page ? `, p. ${citation.page}` : ''}
    </span>
  );
}

function NewDebateDialog({
  open,
  onClose,
  onSubmit,
  busy,
  error,
  question,
  setQuestion,
  project,
}: {
  open: boolean;
  onClose: () => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
  busy: boolean;
  error: string | null;
  question: string;
  setQuestion: (value: string) => void;
  project: Project;
}) {
  const needsKey = error?.toLowerCase().includes('api key') || error?.toLowerCase().includes('llm');

  return (
    <Dialog
      open={open}
      onClose={onClose}
      title="Start a debate"
      description="Agents see only this project’s sources and your question."
      footer={
        <>
          <Button onClick={onClose} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="new-debate-form" variant="primary" loading={busy} icon={<ScaleIcon size={16} />}>
            Run debate
          </Button>
        </>
      }
    >
      <form id="new-debate-form" className="stack" onSubmit={onSubmit}>
        {error ? (
          <Callout tone={needsKey ? 'warning' : 'danger'} title={needsKey ? 'A model key is required' : undefined}>
            <div>{error}</div>
            {needsKey ? (
              <Link to="/settings" style={{ display: 'inline-block', marginTop: 6, fontWeight: 600 }}>
                Open model settings →
              </Link>
            ) : null}
          </Callout>
        ) : null}

        <Field
          label="Question"
          htmlFor="debate-question"
          hint="Leave blank to use the project’s research question."
        >
          <textarea
            id="debate-question"
            className="textarea"
            value={question}
            onChange={(event) => setQuestion(event.target.value)}
            maxLength={4000}
            placeholder={project.researchQuestion ?? 'What should the agents decide?'}
          />
        </Field>

        <div className="inset">
          <div className="label" style={{ marginBottom: 10 }}>
            This run
          </div>
          <div className="row-wrap" style={{ gap: 8 }}>
            <Badge tone="primary">
              <ScaleIcon size={12} /> {project.settings.debaterCount} agents
            </Badge>
            <Badge>
              <ClockIcon size={12} /> {project.settings.debateRounds} round
              {project.settings.debateRounds === 1 ? '' : 's'}
            </Badge>
            <Badge tone={project.sourceCount >= project.settings.minSources ? 'success' : 'warning'}>
              <CheckIcon size={12} /> {project.sourceCount} / {project.settings.minSources} sources
            </Badge>
          </div>
          {project.sourceCount < project.settings.minSources ? (
            <p className="hint" style={{ marginTop: 10 }}>
              The project has fewer than the configured minimum of {project.settings.minSources}{' '}
              sources. The run will continue unless strict source minimum is enabled.
            </p>
          ) : null}
        </div>

        <p className="hint">
          The transcript is saved to this project. Debates can take several minutes and may incur
          provider usage costs.
        </p>
      </form>
    </Dialog>
  );
}
