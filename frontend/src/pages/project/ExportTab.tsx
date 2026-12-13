import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import {
  BookIcon,
  DownloadIcon,
  FileTextIcon,
  GlobeIcon,
  QuoteIcon,
  ScaleIcon,
} from '../../components/icons';
import { useToast } from '../../components/toast';
import { Badge, Button, Callout, LoadingPanel } from '../../components/ui';
import { ApiError } from '../../lib/api';
import { debateApi, exportApi, sourceApi } from '../../lib/endpoints';
import { referenceList } from '../../lib/format';
import { EXPORT_FORMATS } from '../../lib/labels';
import type { Project } from '../../lib/types';

type Format = 'md' | 'html' | 'docx' | 'bibtex';

const FORMAT_ICONS: Record<Format, typeof FileTextIcon> = {
  md: FileTextIcon,
  html: GlobeIcon,
  docx: BookIcon,
  bibtex: QuoteIcon,
};

export function ExportTab({ project }: { project: Project }) {
  const { toast } = useToast();
  const [debateId, setDebateId] = useState('');
  const [downloading, setDownloading] = useState<Format | null>(null);

  const sourcesQuery = useQuery({
    queryKey: ['sources', project.id],
    queryFn: () => sourceApi.list(project.id, { limit: 100 }),
  });

  const debatesQuery = useQuery({
    queryKey: ['debates', project.id],
    queryFn: () => debateApi.list(project.id, { limit: 50 }),
  });

  const sources = sourcesQuery.data?.items ?? [];
  const debates = (debatesQuery.data?.items ?? []).filter(
    (debate) => debate.status === 'completed',
  );
  const references = useMemo(() => referenceList(sources), [sources]);

  async function download(format: Format) {
    setDownloading(format);
    try {
      await exportApi.download(project.id, format, debateId || null);
      toast(`Exported the project as .${EXPORT_FORMATS.find((item) => item.id === format)?.extension ?? format}`, 'success');
    } catch (error) {
      toast(
        error instanceof ApiError ? error.message : 'The export could not be generated.',
        'error',
      );
    } finally {
      setDownloading(null);
    }
  }

  return (
    <div className="stack">
      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>Export the research output</h2>
            <p className="panel-subtitle">
              Harvard citations · {project.sourceCount} source
              {project.sourceCount === 1 ? '' : 's'} ·{' '}
              {debateId ? 'with selected debate' : 'sources only'}
            </p>
          </div>
          <Badge tone="primary">Harvard</Badge>
        </div>
        <div className="panel-body stack">
          {project.sourceCount === 0 ? (
            <Callout tone="warning" title="No sources yet">
              Add sources first. Exports still generate, but a report without evidence is rarely
              useful.
            </Callout>
          ) : null}

          <div className="form-grid">
            <div className="field span-2">
              <label className="label" htmlFor="export-debate">
                Include a debate
              </label>
              <select
                id="export-debate"
                className="select"
                value={debateId}
                onChange={(event) => setDebateId(event.target.value)}
              >
                <option value="">Sources and project metadata only</option>
                {debates.map((debate) => (
                  <option key={debate.id} value={debate.id}>
                    {debate.question.slice(0, 110)}
                  </option>
                ))}
              </select>
              <p className="hint">
                Completed debates add the verdict, transcript and cited synthesis to the report.
                {debates.length === 0 && project.debateCount > 0
                  ? ' No completed debates are available yet.'
                  : ''}
              </p>
            </div>
          </div>
        </div>
      </section>

      <div className="export-grid">
        {EXPORT_FORMATS.map((format) => {
          const Icon = FORMAT_ICONS[format.id];
          return (
            <article className="export-card" key={format.id}>
              <div className="export-icon">
                <Icon size={18} />
              </div>
              <div className="row-between" style={{ alignItems: 'flex-start' }}>
                <h3>{format.label}</h3>
                <Badge tone="outline">.{format.extension}</Badge>
              </div>
              <p>{format.description}</p>
              <div className="row" style={{ marginTop: 4 }}>
                <Button
                  size="sm"
                  variant="secondary"
                  loading={downloading === format.id}
                  disabled={downloading !== null}
                  icon={<DownloadIcon size={15} />}
                  onClick={() => void download(format.id)}
                >
                  Download
                </Button>
              </div>
            </article>
          );
        })}
      </div>

      <section className="panel">
        <div className="panel-head">
          <div>
            <h2>Reference list preview</h2>
            <p className="panel-subtitle">
              Harvard (Cite Them Right) formatting generated from the project library
            </p>
          </div>
          <span className="badge">{references.length} entries</span>
        </div>
        <div className="panel-body">
          {sourcesQuery.isPending ? (
            <LoadingPanel label="Building references…" height={140} />
          ) : references.length === 0 ? (
            <p className="small muted">No references yet.</p>
          ) : (
            <ol
              style={{
                margin: 0,
                paddingLeft: 22,
                display: 'flex',
                flexDirection: 'column',
                gap: 12,
                fontSize: 13,
                lineHeight: 1.6,
                color: 'var(--ink-soft)',
              }}
            >
              {references.map((reference) => (
                <li key={reference.id}>{reference.reference}</li>
              ))}
            </ol>
          )}
          {sourcesQuery.isError ? (
            <Callout tone="danger">
              {sourcesQuery.error instanceof ApiError
                ? sourcesQuery.error.message
                : 'References could not be loaded.'}
            </Callout>
          ) : null}
        </div>
      </section>

      <div className="inset">
        <div className="row" style={{ alignItems: 'flex-start', gap: 10 }}>
          <ScaleIcon size={17} style={{ color: 'var(--primary)', flex: 'none', marginTop: 2 }} />
          <div className="small muted">
            <strong style={{ color: 'var(--ink-soft)' }}>What gets exported.</strong> Project title,
            research question, Harvard reference list and — if selected — the debate verdict and
            transcript. Exports are written to your downloads folder and never leave this machine.
          </div>
        </div>
      </div>
    </div>
  );
}
