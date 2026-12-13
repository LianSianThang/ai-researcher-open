import { useMemo, useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import {
  ArrowRightIcon,
  BookIcon,
  ClockIcon,
  LibraryIcon,
  PlusIcon,
  SearchIcon,
} from '../components/icons';
import { PageHeader, StatCard } from '../components/page';
import { useToast } from '../components/toast';
import {
  Badge,
  Button,
  Callout,
  Dialog,
  EmptyState,
  Field,
  LoadingPanel,
  StatusBadge,
} from '../components/ui';
import { ApiError } from '../lib/api';
import { libraryApi, projectApi } from '../lib/endpoints';
import { formatRelative } from '../lib/format';
import {
  OUTPUT_GENRES,
  OUTPUT_GENRE_LABELS,
} from '../lib/labels';
import type { OutputGenre, Project } from '../lib/types';

export function ProjectsPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { toast } = useToast();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState<'active' | 'archived' | 'all'>('all');

  const projects = useQuery({
    queryKey: ['projects', { status }],
    queryFn: () => projectApi.list({ status, limit: 100 }),
  });

  const stats = useQuery({
    queryKey: ['library', 'stats'],
    queryFn: libraryApi.stats,
  });

  const visible = useMemo(() => {
    const needle = query.trim().toLowerCase();
    const items = projects.data?.items ?? [];
    if (!needle) return items;
    return items.filter(
      (project) =>
        project.title.toLowerCase().includes(needle) ||
        (project.researchQuestion ?? '').toLowerCase().includes(needle) ||
        (project.subject ?? '').toLowerCase().includes(needle),
    );
  }, [projects.data, query]);

  const createMutation = useMutation({
    mutationFn: projectApi.create,
    onSuccess: (project) => {
      toast(`Created “${project.title}”`, 'success');
      setDialogOpen(false);
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
      void queryClient.invalidateQueries({ queryKey: ['library', 'stats'] });
      navigate(`/projects/${project.id}`);
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'Could not create the project.', 'error');
    },
  });

  return (
    <div className="stack">
      <PageHeader
        eyebrow={
          <>
            <span className="live-dot" aria-hidden /> Local workspace
          </>
        }
        title="Research that stays on your machine."
        description="Search the literature, ingest PDFs, interrogate your library and export Harvard-cited work — all from a local SQLite database."
        actions={
          <Button variant="primary" icon={<PlusIcon size={16} />} onClick={() => setDialogOpen(true)}>
            New project
          </Button>
        }
      />

      <div className="stat-grid">
        <StatCard
          value={stats.data?.projects ?? projects.data?.total ?? '—'}
          label="Projects"
          hint="Private to this install"
        />
        <StatCard value={stats.data?.sources ?? '—'} label="Sources" hint="Saved references" />
        <StatCard
          value={stats.data?.documents ?? '—'}
          label="Documents"
          hint="PDFs and imported pages"
        />
        <StatCard
          value={stats.data?.chunks ?? '—'}
          label="Passages"
          hint="Indexed for local recall"
        />
      </div>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>Projects</h2>
            <p className="panel-subtitle">
              {projects.data ? `${projects.data.total} total` : 'Loading your workspace'}
            </p>
          </div>
          <div className="toolbar-row">
            <div className="search-input">
              <SearchIcon size={15} />
              <input
                className="input"
                placeholder="Filter projects…"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                aria-label="Filter projects"
              />
            </div>
            <select
              className="select select-compact"
              value={status}
              onChange={(event) => setStatus(event.target.value as typeof status)}
              aria-label="Filter by status"
            >
              <option value="all">All statuses</option>
              <option value="active">Active</option>
              <option value="archived">Archived</option>
            </select>
          </div>
        </div>

        {projects.isPending ? (
          <LoadingPanel label="Loading projects…" />
        ) : projects.isError ? (
          <EmptyState
            title="Could not load your projects"
            description={
              projects.error instanceof ApiError
                ? projects.error.message
                : 'The local service may still be starting. Refresh in a moment.'
            }
            action={
              <Button size="sm" onClick={() => void projects.refetch()}>
                Try again
              </Button>
            }
          />
        ) : visible.length === 0 ? (
          <EmptyState
            icon={<BookIcon size={22} />}
            title={projects.data?.items.length ? 'No projects match that filter' : 'Start your first project'}
            description={
              projects.data?.items.length
                ? 'Try a different search, or switch the status filter.'
                : 'Give the question a title, set how many sources and debating agents you want, then add PDFs or search the scholarly indexes.'
            }
            action={
              projects.data?.items.length ? (
                <Button
                  size="sm"
                  onClick={() => {
                    setQuery('');
                    setStatus('all');
                  }}
                >
                  Clear filters
                </Button>
              ) : (
                <Button
                  size="sm"
                  variant="primary"
                  icon={<PlusIcon size={15} />}
                  onClick={() => setDialogOpen(true)}
                >
                  New project
                </Button>
              )
            }
          />
        ) : (
          <div className="project-grid">
            {visible.map((project) => (
              <ProjectCard key={project.id} project={project} />
            ))}
          </div>
        )}
      </section>

      <Callout tone="neutral" title="One library, every project">
        <span className="small muted">
          PDFs and web imports are indexed into a shared local library. Use{' '}
          <Link to="/library">Local library</Link> to search across every project without exposing
          anything to the network.
        </span>
      </Callout>

      <NewProjectDialog
        open={dialogOpen}
        busy={createMutation.isPending}
        onClose={() => setDialogOpen(false)}
        onSubmit={(input) => createMutation.mutate(input)}
      />
    </div>
  );
}

function ProjectCard({ project }: { project: Project }) {
  return (
    <Link to={`/projects/${project.id}`} className="project-card">
      <div className="project-card-top">
        <Badge tone="outline">{OUTPUT_GENRE_LABELS[project.outputGenre]}</Badge>
        <StatusBadge status={project.status} />
      </div>
      <h3>{project.title}</h3>
      <p className="project-question">
        {project.researchQuestion || 'No research question yet — add one in project settings.'}
      </p>
      <div className="project-card-meta">
        <span>
          <LibraryIcon size={14} /> {project.sourceCount} source
          {project.sourceCount === 1 ? '' : 's'}
        </span>
        <span>
          <BookIcon size={14} /> {project.debateCount} debate
          {project.debateCount === 1 ? '' : 's'}
        </span>
        <span>
          <ClockIcon size={14} /> {formatRelative(project.updatedAt)}
        </span>
      </div>
      <span className="project-card-link">
        Open workspace <ArrowRightIcon size={14} />
      </span>
    </Link>
  );
}

function NewProjectDialog({
  open,
  busy,
  onClose,
  onSubmit,
}: {
  open: boolean;
  busy: boolean;
  onClose: () => void;
  onSubmit: (input: {
    title: string;
    researchQuestion: string | null;
    subject: string | null;
    settings: {
      outputGenre: OutputGenre;
      minSources: number;
      debaterCount: number;
      debateRounds: number;
    };
  }) => void;
}) {
  const [title, setTitle] = useState('');
  const [researchQuestion, setResearchQuestion] = useState('');
  const [subject, setSubject] = useState('');
  const [genre, setGenre] = useState<OutputGenre>('literature_review');
  const [minSources, setMinSources] = useState(10);
  const [agents, setAgents] = useState(4);
  const [rounds, setRounds] = useState(2);
  const [error, setError] = useState<string | null>(null);

  function reset() {
    setTitle('');
    setResearchQuestion('');
    setSubject('');
    setGenre('literature_review');
    setMinSources(10);
    setAgents(4);
    setRounds(2);
    setError(null);
  }

  function close() {
    if (busy) return;
    setError(null);
    onClose();
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) {
      setError('A project title is required.');
      return;
    }
    setError(null);
    onSubmit({
      title: title.trim(),
      researchQuestion: researchQuestion.trim() || null,
      subject: subject.trim() || null,
      settings: {
        outputGenre: genre,
        minSources,
        debaterCount: agents,
        debateRounds: rounds,
      },
    });
    reset();
  }

  return (
    <Dialog
      open={open}
      onClose={close}
      wide
      title="New research project"
      description="Defaults follow the product brief: 10 sources, 4 debating agents and 2 rounds."
      footer={
        <>
          <Button onClick={close} disabled={busy}>
            Cancel
          </Button>
          <Button type="submit" form="new-project-form" variant="primary" loading={busy}>
            Create project
          </Button>
        </>
      }
    >
      <form id="new-project-form" className="stack" onSubmit={submit}>
        {error ? <Callout tone="danger">{error}</Callout> : null}
        <Field label="Project title" htmlFor="project-title">
          <input
            id="project-title"
            className="input"
            value={title}
            onChange={(event) => setTitle(event.target.value)}
            maxLength={200}
            required
            placeholder="e.g. Sleep and academic performance"
          />
        </Field>
        <Field
          label="Research question"
          htmlFor="project-question"
          optional
          hint="The debate uses this when you do not supply a question."
        >
          <textarea
            id="project-question"
            className="textarea"
            value={researchQuestion}
            onChange={(event) => setResearchQuestion(event.target.value)}
            maxLength={4000}
            placeholder="Does longer sleep duration improve academic performance in university students?"
          />
        </Field>
        <div className="form-grid">
          <Field label="Subject" htmlFor="project-subject" optional>
            <input
              id="project-subject"
              className="input"
              value={subject}
              onChange={(event) => setSubject(event.target.value)}
              maxLength={160}
              placeholder="Psychology"
            />
          </Field>
          <Field label="Output genre" htmlFor="project-genre">
            <select
              id="project-genre"
              className="select"
              value={genre}
              onChange={(event) => setGenre(event.target.value as OutputGenre)}
            >
              {OUTPUT_GENRES.map((value) => (
                <option key={value} value={value}>
                  {OUTPUT_GENRE_LABELS[value]}
                </option>
              ))}
            </select>
          </Field>
        </div>
        <div className="form-grid form-grid-3">
          <Field label="Minimum sources" htmlFor="project-sources" hint="5–50">
            <input
              id="project-sources"
              className="input"
              type="number"
              min={5}
              max={50}
              value={minSources}
              onChange={(event) => setMinSources(Number(event.target.value))}
            />
          </Field>
          <Field label="Debating agents" htmlFor="project-agents" hint="2–8">
            <input
              id="project-agents"
              className="input"
              type="number"
              min={2}
              max={8}
              value={agents}
              onChange={(event) => setAgents(Number(event.target.value))}
            />
          </Field>
          <Field label="Rounds" htmlFor="project-rounds" hint="1–3">
            <input
              id="project-rounds"
              className="input"
              type="number"
              min={1}
              max={3}
              value={rounds}
              onChange={(event) => setRounds(Number(event.target.value))}
            />
          </Field>
        </div>
      </form>
    </Dialog>
  );
}
