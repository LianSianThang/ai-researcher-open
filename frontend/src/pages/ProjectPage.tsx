import { useQuery } from '@tanstack/react-query';
import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import {
  ArrowLeftIcon,
  BookIcon,
  DownloadIcon,
  SettingsIcon,
  SparklesIcon,
  LibraryIcon,
  ScaleIcon,
} from '../components/icons';
import { Badge, EmptyState, LoadingPanel, StatusBadge } from '../components/ui';
import { ApiError } from '../lib/api';
import { projectApi } from '../lib/endpoints';
import { OUTPUT_GENRE_LABELS } from '../lib/labels';
import { formatRelative } from '../lib/format';
import type { Project } from '../lib/types';
import { AskTab } from './project/AskTab';
import { DebatesTab } from './project/DebatesTab';
import { ExportTab } from './project/ExportTab';
import { ProjectSettingsTab } from './project/ProjectSettingsTab';
import { SourcesTab } from './project/SourcesTab';

type TabId = 'sources' | 'ask' | 'debate' | 'export' | 'settings';

const TABS: Array<{ id: TabId; label: string; icon: typeof LibraryIcon }> = [
  { id: 'sources', label: 'Sources', icon: LibraryIcon },
  { id: 'ask', label: 'Ask', icon: SparklesIcon },
  { id: 'debate', label: 'Debate', icon: ScaleIcon },
  { id: 'export', label: 'Export', icon: DownloadIcon },
  { id: 'settings', label: 'Settings', icon: SettingsIcon },
];

export function ProjectPage() {
  const { projectId = '' } = useParams();
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const requested = searchParams.get('tab');
  const active: TabId = TABS.some((tab) => tab.id === requested)
    ? (requested as TabId)
    : 'sources';

  const project = useQuery({
    queryKey: ['project', projectId],
    queryFn: () => projectApi.get(projectId),
    enabled: Boolean(projectId),
  });

  if (project.isPending) {
    return (
      <div className="panel" style={{ marginTop: 40 }}>
        <LoadingPanel label="Opening the project…" height={320} />
      </div>
    );
  }

  if (project.isError || !project.data) {
    return (
      <div className="panel" style={{ marginTop: 40 }}>
        <EmptyState
          icon={<BookIcon size={22} />}
          title="Project not available"
          description={
            project.error instanceof ApiError
              ? project.error.message
              : 'It may have been deleted, or the local service is offline.'
          }
          action={
            <Link to="/" className="btn btn-primary btn-sm">
              Back to projects
            </Link>
          }
        />
      </div>
    );
  }

  return (
    <div className="stack">
      <Link to="/" className="back-link">
        <ArrowLeftIcon size={15} /> All projects
      </Link>

      <ProjectHeader project={project.data} />

      <nav className="tabs project-tabs" aria-label="Project sections">
        {TABS.map((tab) => {
          const Icon = tab.icon;
          const count =
            tab.id === 'sources'
              ? project.data.sourceCount
              : tab.id === 'debate'
                ? project.data.debateCount
                : null;
          return (
            <button
              key={tab.id}
              type="button"
              role="tab"
              aria-selected={active === tab.id}
              className="tab"
              onClick={() => {
                const next = new URLSearchParams(searchParams);
                if (tab.id === 'sources') next.delete('tab');
                else next.set('tab', tab.id);
                setSearchParams(next, { replace: false });
              }}
            >
              <Icon size={16} />
              {tab.label}
              {typeof count === 'number' ? <span className="tab-count">{count}</span> : null}
            </button>
          );
        })}
      </nav>

      {active === 'sources' ? <SourcesTab project={project.data} /> : null}
      {active === 'ask' ? <AskTab project={project.data} /> : null}
      {active === 'debate' ? <DebatesTab project={project.data} /> : null}
      {active === 'export' ? <ExportTab project={project.data} /> : null}
      {active === 'settings' ? (
        <ProjectSettingsTab project={project.data} onDeleted={() => navigate('/')} />
      ) : null}
    </div>
  );
}

function ProjectHeader({ project }: { project: Project }) {
  return (
    <header className="project-header">
      <div className="project-header-main">
        <div className="project-header-badges">
          <Badge tone="primary">{OUTPUT_GENRE_LABELS[project.outputGenre]}</Badge>
          <StatusBadge status={project.status} />
          {project.subject ? <Badge tone="outline">{project.subject}</Badge> : null}
          <span className="tiny muted">Updated {formatRelative(project.updatedAt)}</span>
        </div>
        <h1 className="project-title">{project.title}</h1>
        <p className="project-question-lg">
          {project.researchQuestion || 'No research question yet. Add one in project settings.'}
        </p>
      </div>
      <div className="project-header-stats">
        <div>
          <strong>{project.sourceCount}</strong>
          <span>Sources</span>
        </div>
        <div>
          <strong>{project.debateCount}</strong>
          <span>Debates</span>
        </div>
        <div>
          <strong>{project.settings.debaterCount}</strong>
          <span>Agents</span>
        </div>
      </div>
    </header>
  );
}
