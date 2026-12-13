import { downloadFile, queryString, request } from './api';
import type {
  ApiKey,
  ApiKeyCreateInput,
  ApiKeyList,
  AskResponse,
  DebateCreateResult,
  DebateDetail,
  DebateList,
  DocumentList,
  HealthResponse,
  ImportResult,
  LibraryResponse,
  LibraryStats,
  ManualSourceInput,
  MeResponse,
  Project,
  ProjectCreateInput,
  ProjectList,
  ProjectSettingsPatch,
  ProjectUpdateInput,
  RecallResponse,
  SearchProviderName,
  Source,
  SourceList,
  SourceSearchResponse,
  SourceType,
} from './types';

export const projectApi = {
  list(params: { q?: string; status?: 'active' | 'archived' | 'all'; page?: number; limit?: number } = {}) {
    return request<ProjectList>(`/projects${queryString(params)}`);
  },
  create(input: ProjectCreateInput) {
    return request<Project>(`/projects`, { method: 'POST', body: input });
  },
  get(projectId: string) {
    return request<Project>(`/projects/${projectId}`);
  },
  update(projectId: string, input: ProjectUpdateInput) {
    return request<Project>(`/projects/${projectId}`, { method: 'PATCH', body: input });
  },
  remove(projectId: string) {
    return request<{ success: boolean }>(`/projects/${projectId}`, { method: 'DELETE' });
  },
  updateSettings(projectId: string, settings: ProjectSettingsPatch) {
    return request<Project>(`/projects/${projectId}`, {
      method: 'PATCH',
      body: { settings } satisfies ProjectUpdateInput,
    });
  },
};

export const sourceApi = {
  list(projectId: string, params: { q?: string; page?: number; limit?: number } = {}) {
    return request<SourceList>(`/projects/${projectId}/sources${queryString(params)}`);
  },
  search(
    projectId: string,
    input: { query: string; limit: number; providers: SearchProviderName[] },
  ) {
    return request<SourceSearchResponse>(`/projects/${projectId}/sources/search`, {
      method: 'POST',
      body: input,
    });
  },
  add(
    projectId: string,
    input: {
      title: string;
      authors: ManualSourceInput['authors'];
      year: number | null;
      doi: string | null;
      url: string | null;
      venue: string | null;
      abstract: string | null;
      sourceType: SourceType;
      provider?: string | null;
      citedByCount?: number | null;
      extra?: Record<string, unknown>;
    },
  ) {
    return request<Source>(`/projects/${projectId}/sources`, {
      method: 'POST',
      body: input,
    });
  },
  remove(projectId: string, sourceId: string) {
    return request<{ success: boolean }>(`/projects/${projectId}/sources/${sourceId}`, {
      method: 'DELETE',
    });
  },
  documents(projectId: string) {
    return request<DocumentList>(`/projects/${projectId}/documents`);
  },
  removeDocument(projectId: string, documentId: string) {
    return request<{ success: boolean }>(`/projects/${projectId}/documents/${documentId}`, {
      method: 'DELETE',
    });
  },
  upload(projectId: string, file: File, title?: string, signal?: AbortSignal) {
    const body = new FormData();
    body.append('file', file);
    if (title?.trim()) body.append('title', title.trim());
    return request<ImportResult>(`/projects/${projectId}/sources/upload`, {
      method: 'POST',
      body,
      signal,
    });
  },
  importUrl(projectId: string, input: { url: string; title?: string | null }, signal?: AbortSignal) {
    return request<ImportResult>(`/projects/${projectId}/sources/import-url`, {
      method: 'POST',
      body: input,
      signal,
    });
  },
  ask(
    projectId: string,
    input: { question: string; topK?: number; sourceIds?: string[] | null },
    signal?: AbortSignal,
  ) {
    return request<AskResponse>(`/projects/${projectId}/ask`, {
      method: 'POST',
      body: input,
      signal,
    });
  },
};

export const debateApi = {
  list(projectId: string, params: { page?: number; limit?: number } = {}) {
    return request<DebateList>(`/projects/${projectId}/debates${queryString(params)}`);
  },
  create(
    projectId: string,
    input: { question?: string | null; config?: ProjectSettingsPatch | null },
  ) {
    return request<DebateCreateResult>(`/projects/${projectId}/debates`, {
      method: 'POST',
      body: input,
    });
  },
  get(runId: string) {
    return request<DebateDetail>(`/debates/${runId}`);
  },
  remove(runId: string) {
    return request<{ success: boolean }>(`/debates/${runId}`, { method: 'DELETE' });
  },
};

const EXPORT_EXTENSIONS = {
  md: 'md',
  html: 'html',
  docx: 'docx',
  bibtex: 'bib',
} as const;

export const exportApi = {
  path(projectId: string, format: keyof typeof EXPORT_EXTENSIONS, debateId?: string | null) {
    return `/projects/${projectId}/export${queryString({ format, debate_id: debateId ?? null })}`;
  },
  download(projectId: string, format: keyof typeof EXPORT_EXTENSIONS, debateId?: string | null) {
    const projectSlug = projectId.slice(0, 8);
    return downloadFile(
      exportApi.path(projectId, format, debateId),
      `ai-researcher-${projectSlug}.${EXPORT_EXTENSIONS[format]}`,
    );
  },
};

export const libraryApi = {
  stats() {
    return request<LibraryStats>(`/library/stats`);
  },
  documents(params: { page?: number; limit?: number } = {}) {
    return request<LibraryResponse>(`/library${queryString(params)}`);
  },
  recall(q: string, limit = 20) {
    return request<RecallResponse>(`/recall${queryString({ q, limit })}`);
  },
};

export const keyApi = {
  list() {
    return request<ApiKeyList>(`/keys`);
  },
  create(input: ApiKeyCreateInput) {
    return request<ApiKey>(`/keys`, { method: 'POST', body: input });
  },
  remove(keyId: string) {
    return request<{ success: boolean }>(`/keys/${keyId}`, { method: 'DELETE' });
  },
};

export const systemApi = {
  health() {
    return request<HealthResponse>(`/health`);
  },
  me() {
    return request<MeResponse>(`/auth/me`);
  },
};
