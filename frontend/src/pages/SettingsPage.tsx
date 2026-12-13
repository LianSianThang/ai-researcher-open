import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useToast } from '../components/toast';
import {
  ArrowRightIcon,
  KeyIcon,
  PlusIcon,
  ShieldIcon,
  SparklesIcon,
  TrashIcon,
} from '../components/icons';
import {
  Badge,
  Button,
  Callout,
  ConfirmDialog,
  Dialog,
  Field,
  IconButton,
  LoadingPanel,
} from '../components/ui';
import { PageHeader } from '../components/page';
import { ApiError } from '../lib/api';
import { keyApi, systemApi } from '../lib/endpoints';
import { formatDate } from '../lib/format';
import { KEY_PROVIDERS, KEY_PROVIDER_DEFAULTS, PROVIDER_LABELS } from '../lib/labels';
import type { ApiKey, KeyProvider } from '../lib/types';

export function SettingsPage() {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [addingKey, setAddingKey] = useState(false);
  const [pendingDelete, setPendingDelete] = useState<ApiKey | null>(null);

  const keysQuery = useQuery({
    queryKey: ['keys'],
    queryFn: () => keyApi.list(),
  });

  const health = useQuery({
    queryKey: ['health'],
    queryFn: systemApi.health,
    retry: 1,
  });

  const deleteMutation = useMutation({
    mutationFn: (key: ApiKey) => keyApi.remove(key.id),
    onSuccess: () => {
      toast('API key removed', 'success');
      setPendingDelete(null);
      void queryClient.invalidateQueries({ queryKey: ['keys'] });
      void queryClient.invalidateQueries({ queryKey: ['project'] });
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'Could not remove the key.', 'error');
    },
  });

  const keys = keysQuery.data?.items ?? [];

  return (
    <div className="stack">
      <PageHeader
        eyebrow={
          <>
            <span className="live-dot" aria-hidden /> Local installation
          </>
        }
        title="Models & settings"
        description="Bring your own key for OpenAI, Anthropic, a local Ollama server or any OpenAI-compatible endpoint. Keys are encrypted before they touch the local database."
        actions={
          <Button
            variant="primary"
            icon={<PlusIcon size={15} />}
            onClick={() => setAddingKey(true)}
          >
            Add key
          </Button>
        }
      />

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>Model API keys</h2>
            <p className="panel-subtitle">
              By default the desktop app uses whichever key is usable first. Each project can pick a
              specific key instead.
            </p>
          </div>
          <KeyIcon size={20} className="panel-head-icon" />
        </div>

        <div className="panel-body">
          {keysQuery.isPending ? (
            <LoadingPanel label="Loading keys…" height={120} />
          ) : keysQuery.isError ? (
            <Callout tone="danger">
              {keysQuery.error instanceof ApiError
                ? keysQuery.error.message
                : 'Keys could not be loaded.'}
            </Callout>
          ) : keys.length === 0 ? (
            <div className="empty" style={{ padding: '30px 12px' }}>
              <div className="empty-icon">
                <KeyIcon size={21} />
              </div>
              <h3>No model keys yet</h3>
              <p>
                Browse, ingest and search without a key. Debates and model-written answers need a
                configured provider; extractive answers work offline.
              </p>
              <Button
                variant="primary"
                size="sm"
                icon={<PlusIcon size={15} />}
                onClick={() => setAddingKey(true)}
              >
                Add your first key
              </Button>
            </div>
          ) : (
            <div>
              {keys.map((key) => (
                <div className="key-item" key={key.id}>
                  <div className="empty-icon" style={{ width: 36, height: 36, borderRadius: 9 }}>
                    <KeyIcon size={16} />
                  </div>
                  <div className="key-main">
                    <div className="key-label">
                      {key.label}{' '}
                      <span className="badge" style={{ marginLeft: 6 }}>
                        {PROVIDER_LABELS[key.provider] ?? key.provider}
                      </span>
                    </div>
                    <div className="key-meta">
                      <span className="mono">{key.maskedKey}</span>
                      {key.model ? <span>{key.model}</span> : null}
                      {key.baseUrl ? <span className="truncate">{key.baseUrl}</span> : null}
                      <span>Added {formatDate(key.createdAt)}</span>
                      {key.lastUsedAt ? <span>Last used {formatDate(key.lastUsedAt)}</span> : null}
                    </div>
                  </div>
                  <IconButton
                    label={`Remove ${key.label}`}
                    variant="danger-ghost"
                    onClick={() => setPendingDelete(key)}
                  >
                    <TrashIcon size={16} />
                  </IconButton>
                </div>
              ))}
            </div>
          )}

          <div style={{ marginTop: 18 }}>
            <Callout tone="info" title="How keys are stored">
              Keys are encrypted with AES-256-GCM using a local secret that never leaves this
              machine. Only the last few characters are displayed. Deletes take effect immediately.
            </Callout>
          </div>
        </div>
      </section>

      <div className="grid-2">
        <section className="panel">
          <div className="panel-head">
            <div>
              <h3>This installation</h3>
              <p className="panel-subtitle">A private Python service on 127.0.0.1.</p>
            </div>
            {health.data ? (
              <Badge tone={health.data.localMode ? 'success' : 'warning'} dot>
                {health.data.localMode ? 'Local mode' : 'Server mode'}
              </Badge>
            ) : null}
          </div>
          <div className="panel-body stack-sm">
            <div className="row-between small">
              <span className="muted">Service</span>
              <span>{health.isError ? 'Offline' : health.isPending ? 'Starting…' : 'Ready'}</span>
            </div>
            <div className="row-between small">
              <span className="muted">Version</span>
              <span>{health.data?.version ?? '—'}</span>
            </div>
            <div className="row-between small">
              <span className="muted">Endpoint</span>
              <span className="mono">127.0.0.1:8787</span>
            </div>
            <div className="row-between small">
              <span className="muted">Database</span>
              <span>SQLite + FTS5</span>
            </div>
            <div className="row-between small">
              <span className="muted">Citation style</span>
              <span>Harvard (Cite Them Right)</span>
            </div>
            <p className="hint" style={{ marginTop: 6 }}>
              The desktop shell starts the API as a sidecar and points it at the operating system’s
              app-data folder. Nothing listens on the network.
            </p>
          </div>
        </section>

        <section className="panel">
          <div className="panel-head">
            <div>
              <h3>Local-only capabilities</h3>
              <p className="panel-subtitle">What the desktop edition adds.</p>
            </div>
            <SparklesIcon size={20} className="panel-head-icon" />
          </div>
          <div className="panel-body">
            <div className="row" style={{ alignItems: 'flex-start', gap: 10 }}>
              <ShieldIcon size={17} style={{ color: 'var(--primary)', flex: 'none', marginTop: 2 }} />
              <div className="small muted stack-sm">
                <span>— PDF ingestion with page-level citations</span>
                <span>— Full-text search and cross-project recall</span>
                <span>— Extractive answers that work without a model key</span>
                <span>— Local Ollama models and custom OpenAI-compatible endpoints</span>
              </div>
            </div>
            <div className="row" style={{ marginTop: 14 }}>
              <Badge tone="outline">Windows</Badge>
              <Badge tone="outline">macOS later</Badge>
              <Badge tone="outline">AGPL-3.0</Badge>
            </div>
          </div>
        </section>
      </div>

      <p className="legal center">
        AI Researcher Open is open source under AGPL-3.0. Always verify generated claims against the
        cited sources before submitting academic work.{' '}
        <Link to="/">
          Back to workspace <ArrowRightIcon size={12} />
        </Link>
      </p>

      <AddKeyDialog open={addingKey} onClose={() => setAddingKey(false)} />

      <ConfirmDialog
        open={Boolean(pendingDelete)}
        title="Remove this API key?"
        description={
          <>
            <strong>{pendingDelete?.label}</strong> will stop working immediately. Any project that
            references this key will fall back to the automatic selection unless another key is
            configured.
          </>
        }
        confirmLabel="Remove key"
        destructive
        busy={deleteMutation.isPending}
        onCancel={() => setPendingDelete(null)}
        onConfirm={() => {
          if (pendingDelete) deleteMutation.mutate(pendingDelete);
        }}
      />
    </div>
  );
}

const PROVIDER_HINTS: Record<KeyProvider, string> = {
  openai: 'sk-…',
  anthropic: 'sk-ant-…',
  ollama: 'Any placeholder, e.g. ollama',
  custom: 'Paste the gateway token',
};

function AddKeyDialog({ open, onClose }: { open: boolean; onClose: () => void }) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const [provider, setProvider] = useState<KeyProvider>('openai');
  const [label, setLabel] = useState(KEY_PROVIDER_DEFAULTS.openai.label);
  const [apiKey, setApiKey] = useState('');
  const [baseUrl, setBaseUrl] = useState('');
  const [model, setModel] = useState(KEY_PROVIDER_DEFAULTS.openai.model);
  const [error, setError] = useState<string | null>(null);

  const mutation = useMutation({
    mutationFn: () =>
      keyApi.create({
        provider,
        label: label.trim(),
        apiKey: apiKey.trim(),
        baseUrl: baseUrl.trim() || null,
        model: model.trim() || null,
      }),
    onSuccess: () => {
      toast('API key saved', 'success');
      void queryClient.invalidateQueries({ queryKey: ['keys'] });
      setApiKey('');
      setBaseUrl('');
      setModel('');
      setError(null);
      onClose();
    },
    onError: (caught) => {
      setError(caught instanceof ApiError ? caught.message : 'Could not save the key.');
    },
  });

  function changeProvider(next: KeyProvider) {
    setProvider(next);
    const option = KEY_PROVIDER_DEFAULTS[next];
    setLabel(option.label);
    setModel(option.model);
    setBaseUrl(next === 'ollama' || next === 'custom' ? option.baseUrl : '');
    setError(null);
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    if (!label.trim()) {
      setError('Add a label so you can recognise the key later.');
      return;
    }
    if (!apiKey.trim()) {
      setError(
        provider === 'ollama'
          ? 'Ollama does not check the value, but the backend needs a placeholder — try “ollama”.'
          : 'Paste the provider API key.',
      );
      return;
    }
    if (baseUrl.trim() && !/^https?:\/\//i.test(baseUrl.trim())) {
      setError('Base URL must start with http:// or https://');
      return;
    }
    mutation.mutate();
  }

  function close() {
    if (mutation.isPending) return;
    setError(null);
    onClose();
  }

  const needsBaseUrl = provider === 'custom' || provider === 'ollama';

  return (
    <Dialog
      open={open}
      onClose={close}
      title="Add a model key"
      description="Stored encrypted in the local database. You can remove it at any time."
      footer={
        <>
          <Button onClick={close} disabled={mutation.isPending}>
            Cancel
          </Button>
          <Button
            type="submit"
            form="add-key-form"
            variant="primary"
            loading={mutation.isPending}
            icon={<KeyIcon size={15} />}
          >
            Save key
          </Button>
        </>
      }
    >
      <form id="add-key-form" className="stack" onSubmit={submit}>
        {error ? <Callout tone="danger">{error}</Callout> : null}

        <Field label="Provider" htmlFor="key-provider">
          <select
            id="key-provider"
            className="select"
            value={provider}
            onChange={(event) => changeProvider(event.target.value as KeyProvider)}
          >
            {KEY_PROVIDERS.map((value) => (
              <option key={value} value={value}>
                {KEY_PROVIDER_DEFAULTS[value].label}
              </option>
            ))}
          </select>
        </Field>

        <Field label="Label" htmlFor="key-label" hint="A short name you will recognise.">
          <input
            id="key-label"
            className="input"
            value={label}
            onChange={(event) => setLabel(event.target.value)}
            maxLength={80}
            required
          />
        </Field>

        <Field
          label="API key"
          htmlFor="key-secret"
          hint={
            provider === 'ollama'
              ? 'Ollama ignores this; use “ollama”.'
              : 'Pasted once and encrypted before storage.'
          }
        >
          <input
            id="key-secret"
            className="input"
            type="password"
            value={apiKey}
            onChange={(event) => setApiKey(event.target.value)}
            placeholder={PROVIDER_HINTS[provider]}
            autoComplete="off"
            maxLength={500}
            required
          />
        </Field>

        <Field
          label="Base URL"
          htmlFor="key-base-url"
          optional={!needsBaseUrl}
          hint={
            provider === 'ollama'
              ? 'Use the OpenAI-compatible endpoint, e.g. http://127.0.0.1:11434/v1'
              : 'Only needed for custom gateways or self-hosted endpoints.'
          }
        >
          <input
            id="key-base-url"
            className="input"
            value={baseUrl}
            onChange={(event) => setBaseUrl(event.target.value)}
            placeholder={
              provider === 'ollama' ? 'http://127.0.0.1:11434/v1' : 'https://api.example.com/v1'
            }
            maxLength={500}
          />
        </Field>

        <Field
          label="Default model"
          htmlFor="key-model"
          optional
          hint="Leave blank to use the provider’s default model."
        >
          <input
            id="key-model"
            className="input"
            value={model}
            onChange={(event) => setModel(event.target.value)}
            placeholder="gpt-4.1-mini"
            maxLength={120}
          />
        </Field>

        <Callout tone="info">
          When a debate or model answer runs, the question and retrieved passages are sent directly
          to the selected provider from this machine. Nothing is proxied through a shared server.
        </Callout>
      </form>
    </Dialog>
  );
}
