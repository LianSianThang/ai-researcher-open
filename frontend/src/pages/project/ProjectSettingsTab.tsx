import { useState, type FormEvent } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { useToast } from '../../components/toast';
import {
  AlertIcon,
  KeyIcon,
  ShieldIcon,
  TrashIcon,
} from '../../components/icons';
import {
  Badge,
  Button,
  Callout,
  ConfirmDialog,
  Field,
} from '../../components/ui';
import { ApiError } from '../../lib/api';
import { keyApi, projectApi } from '../../lib/endpoints';
import { formatDateTime } from '../../lib/format';
import { OUTPUT_GENRES, OUTPUT_GENRE_LABELS } from '../../lib/labels';
import type { OutputGenre, Project } from '../../lib/types';

export function ProjectSettingsTab({
  project,
  onDeleted,
}: {
  project: Project;
  onDeleted?: () => void;
}) {
  const { toast } = useToast();
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  const [title, setTitle] = useState(project.title);
  const [researchQuestion, setResearchQuestion] = useState(project.researchQuestion ?? '');
  const [subject, setSubject] = useState(project.subject ?? '');
  const [genre, setGenre] = useState<OutputGenre>(project.outputGenre);
  const [debaterCount, setDebaterCount] = useState(project.settings.debaterCount);
  const [minSources, setMinSources] = useState(project.settings.minSources);
  const [debateRounds, setDebateRounds] = useState(project.settings.debateRounds);
  const [strictSourceMinimum, setStrictSourceMinimum] = useState(
    project.settings.strictSourceMinimum,
  );
  const [autoSearch, setAutoSearch] = useState(project.settings.autoSearch);
  const [llmApiKeyId, setLlmApiKeyId] = useState(project.settings.llmApiKeyId ?? '');
  const [llmModel, setLlmModel] = useState(project.settings.llmModel ?? '');
  const [formError, setFormError] = useState<string | null>(null);
  const [deleteOpen, setDeleteOpen] = useState(false);

  const keysQuery = useQuery({
    queryKey: ['keys'],
    queryFn: () => keyApi.list(),
  });

  const saveMutation = useMutation({
    mutationFn: () =>
      projectApi.update(project.id, {
        title: title.trim(),
        researchQuestion: researchQuestion.trim() || null,
        subject: subject.trim() || null,
        settings: {
          outputGenre: genre,
          debaterCount,
          minSources,
          debateRounds,
          strictSourceMinimum,
          autoSearch,
          llmApiKeyId: llmApiKeyId || null,
          llmModel: llmModel.trim() || null,
        },
      }),
    onSuccess: (updated) => {
      toast('Project settings saved', 'success');
      void queryClient.invalidateQueries({ queryKey: ['project', project.id] });
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
      void queryClient.setQueryData(['project', project.id], updated);
    },
    onError: (error) => {
      setFormError(error instanceof ApiError ? error.message : 'Could not save the settings.');
    },
  });

  const archiveMutation = useMutation({
    mutationFn: () =>
      projectApi.update(project.id, {
        status: project.status === 'archived' ? 'active' : 'archived',
      }),
    onSuccess: () => {
      toast(project.status === 'archived' ? 'Project restored' : 'Project archived', 'success');
      void queryClient.invalidateQueries({ queryKey: ['project', project.id] });
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'Could not update the project.', 'error');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: () => projectApi.remove(project.id),
    onSuccess: () => {
      toast('Project deleted', 'success');
      void queryClient.invalidateQueries({ queryKey: ['projects'] });
      void queryClient.invalidateQueries({ queryKey: ['library'] });
      if (onDeleted) onDeleted();
      else navigate('/', { replace: true });
    },
    onError: (error) => {
      toast(error instanceof ApiError ? error.message : 'Could not delete the project.', 'error');
    },
  });

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setFormError(null);
    if (!title.trim()) {
      setFormError('The project needs a title.');
      return;
    }
    if (minSources < 5 || minSources > 50) {
      setFormError('Minimum sources must be between 5 and 50.');
      return;
    }
    if (debaterCount < 2 || debaterCount > 8) {
      setFormError('Agent count must be between 2 and 8.');
      return;
    }
    if (debateRounds < 1 || debateRounds > 3) {
      setFormError('Rounds must be between 1 and 3.');
      return;
    }
    saveMutation.mutate();
  }

  const keys = keysQuery.data?.items ?? [];

  return (
    <div className="settings-layout">
      <div>
        <form className="panel" onSubmit={submit}>
          <div className="panel-head">
            <div>
              <h2>Project settings</h2>
              <p className="panel-subtitle">
                Defaults for debates and exports. Individual runs use these values.
              </p>
            </div>
            <Button type="submit" variant="primary" loading={saveMutation.isPending}>
              Save changes
            </Button>
          </div>

          <div className="panel-body stack">
            {formError ? <Callout tone="danger">{formError}</Callout> : null}
            {saveMutation.isSuccess ? (
              <Callout tone="success">Settings saved.</Callout>
            ) : null}

            <Field label="Project title" htmlFor="settings-title">
              <input
                id="settings-title"
                className="input"
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                maxLength={200}
                required
              />
            </Field>

            <Field
              label="Research question"
              htmlFor="settings-question"
              optional
              hint="Used as the debate question when none is supplied."
            >
              <textarea
                id="settings-question"
                className="textarea"
                value={researchQuestion}
                onChange={(event) => setResearchQuestion(event.target.value)}
                maxLength={4000}
              />
            </Field>

            <div className="form-grid">
              <Field label="Subject" htmlFor="settings-subject" optional>
                <input
                  id="settings-subject"
                  className="input"
                  value={subject}
                  onChange={(event) => setSubject(event.target.value)}
                  maxLength={160}
                  placeholder="Psychology"
                />
              </Field>
              <Field label="Output genre" htmlFor="settings-genre">
                <select
                  id="settings-genre"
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

            <div>
              <div className="row-between" style={{ marginBottom: 10 }}>
                <div className="label" style={{ margin: 0 }}>
                  Debate configuration
                </div>
                <Badge tone="outline">Harvard · English</Badge>
              </div>
              <div className="inset form-grid">
                <Field label="Minimum sources" htmlFor="settings-min-sources" hint="5–50">
                  <input
                    id="settings-min-sources"
                    className="input"
                    type="number"
                    min={5}
                    max={50}
                    value={minSources}
                    onChange={(event) => setMinSources(Number(event.target.value))}
                  />
                </Field>
                <Field label="Debating agents" htmlFor="settings-agents" hint="2–8">
                  <input
                    id="settings-agents"
                    className="input"
                    type="number"
                    min={2}
                    max={8}
                    value={debaterCount}
                    onChange={(event) => setDebaterCount(Number(event.target.value))}
                  />
                </Field>
                <Field label="Rounds" htmlFor="settings-rounds" hint="1–3">
                  <input
                    id="settings-rounds"
                    className="input"
                    type="number"
                    min={1}
                    max={3}
                    value={debateRounds}
                    onChange={(event) => setDebateRounds(Number(event.target.value))}
                  />
                </Field>
                <div className="stack-sm" style={{ alignSelf: 'center', paddingTop: 18 }}>
                  <label className="checkbox">
                    <input
                      type="checkbox"
                      checked={strictSourceMinimum}
                      onChange={(event) => setStrictSourceMinimum(event.target.checked)}
                    />
                    <span>
                      Strict minimum
                      <span className="hint" style={{ display: 'block' }}>
                        Refuse to run below {minSources} sources.
                      </span>
                    </span>
                  </label>
                  <label className="checkbox">
                    <input
                      type="checkbox"
                      checked={autoSearch}
                      onChange={(event) => setAutoSearch(event.target.checked)}
                    />
                    <span>
                      Auto-search suggested
                      <span className="hint" style={{ display: 'block' }}>
                        Surface suggested queries while gathering sources.
                      </span>
                    </span>
                  </label>
                </div>
              </div>
            </div>

            <div>
              <div className="label" style={{ marginBottom: 10, display: 'flex', gap: 6 }}>
                <KeyIcon size={15} /> Model
              </div>
              <div className="inset stack-sm">
                <Field
                  label="API key"
                  htmlFor="settings-key"
                  hint={
                    keys.length
                      ? 'Choose which saved key this project uses. “Automatic” uses the first usable key.'
                      : 'No keys saved yet. Add one in Models & settings.'
                  }
                >
                  <select
                    id="settings-key"
                    className="select"
                    value={llmApiKeyId}
                    onChange={(event) => setLlmApiKeyId(event.target.value)}
                  >
                    <option value="">Automatic (first usable key)</option>
                    {keys.map((key) => (
                      <option key={key.id} value={key.id}>
                        {key.label} · {key.provider}
                        {key.model ? ` · ${key.model}` : ''}
                      </option>
                    ))}
                  </select>
                </Field>
                <Field
                  label="Model override"
                  htmlFor="settings-model"
                  optional
                  hint="For custom OpenAI-compatible endpoints. Leave blank to use the provider default."
                >
                  <input
                    id="settings-model"
                    className="input"
                    value={llmModel}
                    onChange={(event) => setLlmModel(event.target.value)}
                    maxLength={120}
                    placeholder="gpt-4.1-mini"
                  />
                </Field>
                {!keys.length ? (
                  <p className="hint">
                    Add a key on the <Link to="/settings">Models &amp; settings</Link> page. Keys are
                    encrypted at rest with AES-256-GCM.
                  </p>
                ) : null}
              </div>
            </div>
          </div>
        </form>

        <div className="panel">
          <div className="panel-head">
            <div>
              <h2>Project status</h2>
              <p className="panel-subtitle">
                Archived projects are hidden from the active filter but never deleted.
              </p>
            </div>
            <Button
              variant="secondary"
              loading={archiveMutation.isPending}
              onClick={() => archiveMutation.mutate()}
            >
              {project.status === 'archived' ? 'Restore project' : 'Archive project'}
            </Button>
          </div>
        </div>
      </div>

      <aside className="stack">
        <div className="panel">
          <div className="panel-head">
            <h3>Details</h3>
          </div>
          <div className="panel-body stack-sm">
            <div className="row-between small">
              <span className="muted">Created</span>
              <span>{formatDateTime(project.createdAt)}</span>
            </div>
            <div className="row-between small">
              <span className="muted">Updated</span>
              <span>{formatDateTime(project.updatedAt)}</span>
            </div>
            <div className="row-between small">
              <span className="muted">Sources</span>
              <span>{project.sourceCount}</span>
            </div>
            <div className="row-between small">
              <span className="muted">Debates</span>
              <span>{project.debateCount}</span>
            </div>
            <div className="row-between small">
              <span className="muted">Citation style</span>
              <span>Harvard</span>
            </div>
            <div className="row-between small">
              <span className="muted">Language</span>
              <span>English</span>
            </div>
          </div>
        </div>

        <div className="inset">
          <div className="row" style={{ alignItems: 'flex-start', gap: 9 }}>
            <ShieldIcon size={16} style={{ color: 'var(--success)', flex: 'none', marginTop: 2 }} />
            <p className="hint" style={{ margin: 0 }}>
              This project’s question, sources, transcripts and exports stay in the local SQLite
              database. Nothing is uploaded unless you call a model provider.
            </p>
          </div>
        </div>

        <div className="panel" style={{ borderColor: '#f0d2cd' }}>
          <div className="panel-head">
            <div>
              <h3 style={{ color: 'var(--danger)' }}>Danger zone</h3>
              <p className="panel-subtitle">
                Deleting removes the project, its sources and debate history.
              </p>
            </div>
          </div>
          <div className="panel-body">
            <Button
              variant="danger"
              icon={<TrashIcon size={16} />}
              onClick={() => setDeleteOpen(true)}
            >
              Delete project
            </Button>
          </div>
        </div>
      </aside>

      <ConfirmDialog
        open={deleteOpen}
        title="Delete this project?"
        description={
          <div className="stack-sm">
            <p>
              <strong>{project.title}</strong> and its {project.sourceCount} source
              {project.sourceCount === 1 ? '' : 's'}, {project.debateCount} debate
              {project.debateCount === 1 ? '' : 's'} and exports will be permanently deleted.
            </p>
            <Callout tone="warning">
              <span className="row" style={{ gap: 7 }}>
                <AlertIcon size={15} /> This cannot be undone.
              </span>
            </Callout>
          </div>
        }
        confirmLabel="Delete project"
        destructive
        busy={deleteMutation.isPending}
        onCancel={() => setDeleteOpen(false)}
        onConfirm={() => deleteMutation.mutate()}
      />
    </div>
  );
}
