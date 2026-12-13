import { useQuery } from '@tanstack/react-query';
import { NavLink, Outlet } from 'react-router-dom';
import {
  ArrowRightIcon,
  BookIcon,
  LibraryIcon,
  LogoMark,
  RefreshIcon,
  SettingsIcon,
  ShieldIcon,
} from './icons';
import { systemApi } from '../lib/endpoints';
import { ApiError, isTauriRuntime } from '../lib/api';
import { Button, Spinner } from './ui';

const NAV = [
  { to: '/', label: 'Projects', icon: BookIcon, end: true },
  { to: '/library', label: 'Local library', icon: LibraryIcon, end: false },
  { to: '/settings', label: 'Models & settings', icon: SettingsIcon, end: false },
] as const;

// The packaged sidecar needs a few seconds to boot. Retry health checks long
// enough that routed pages are not mounted against a service that is still
// starting, but stop after roughly 20 seconds so the offline panel can appear.
// Browser and `tauri dev` sessions expect the API to be up already.
const HEALTH_RETRIES = import.meta.env.DEV ? 2 : isTauriRuntime() ? 12 : 2;

function StartupPanel({ offline, onRetry }: { offline: boolean; onRetry: () => void }) {
  return (
    <div className="startup-stage">
      <div className="startup-card" role="status" aria-live="polite">
        <span className="startup-mark">
          <LogoMark size={28} />
        </span>
        <p className="page-eyebrow">Local-first research</p>
        <h1 className="startup-title">
          {offline ? 'The local service is not responding' : 'Starting your research service…'}
        </h1>
        <p className="page-lede">
          {offline
            ? 'The bundled Python sidecar did not answer on 127.0.0.1:8787. First launches can take a little longer while security software scans the new app.'
            : 'The bundled Python sidecar is opening the local database and warming the search index. Your data stays on this machine.'}
        </p>
        <div className="startup-status">
          {offline ? (
            <Button variant="primary" icon={<RefreshIcon size={15} />} onClick={onRetry}>
              Try again
            </Button>
          ) : (
            <>
              <Spinner />
              <span>Usually a few seconds on first launch</span>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export function AppShell() {
  const health = useQuery({
    queryKey: ['health'],
    queryFn: systemApi.health,
    retry: (failureCount, error) =>
      error instanceof ApiError && error.status === 0
        ? failureCount < HEALTH_RETRIES
        : failureCount < 2,
    retryDelay: (failureCount) => Math.min(1000 + failureCount * 200, 2000),
    refetchInterval: (query) => (query.state.status === 'error' ? 5_000 : 30_000),
    staleTime: 10_000,
  });

  const offline = health.isError;
  const state = health.isPending ? 'starting' : offline ? 'offline' : 'ready';

  return (
    <div className="desktop-shell">
      <aside className="sidebar">
        <NavLink to="/" className="sidebar-brand" aria-label="AI Researcher home">
          <span className="brand-mark">
            <LogoMark size={22} />
          </span>
          <span>
            <span className="brand-name">AI Researcher</span>
            <span className="brand-sub">Open · local-first</span>
          </span>
        </NavLink>

        <div className="sidebar-group-label">Workspace</div>
        <nav className="sidebar-nav" aria-label="Primary">
          {NAV.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) => `nav-link${isActive ? ' active' : ''}`}
              >
                <Icon size={18} />
                <span>{item.label}</span>
                <ArrowRightIcon size={14} className="nav-arrow" />
              </NavLink>
            );
          })}
        </nav>

        <div className="sidebar-spacer" />

        <div className="sidebar-foot">
          <div className={`backend-state backend-${state}`} role="status">
            <span className="backend-dot" aria-hidden />
            <div>
              <strong>
                {state === 'ready'
                  ? 'Local service ready'
                  : state === 'starting'
                    ? 'Starting local service…'
                    : 'Local service offline'}
              </strong>
              <span className="tiny muted">
                {state === 'ready'
                  ? `v${health.data?.version ?? '0.1.0'} · 127.0.0.1:8787`
                  : 'The Python sidecar runs on this machine only.'}
              </span>
            </div>
            <button
              type="button"
              className="btn btn-ghost btn-icon btn-sm"
              aria-label="Check local service"
              title="Check local service"
              onClick={() => void health.refetch()}
            >
              <RefreshIcon size={14} />
            </button>
          </div>
          <div className="sidebar-note">
            <ShieldIcon size={15} />
            <span>Research data never leaves this computer.</span>
          </div>
        </div>
      </aside>

      <div className="desktop-main">
        <main className="page">
          {health.isSuccess ? (
            <Outlet />
          ) : (
            <StartupPanel offline={offline} onRetry={() => void health.refetch()} />
          )}
        </main>
      </div>
    </div>
  );
}
