export type SourceType =
  | 'journal_article'
  | 'book'
  | 'book_chapter'
  | 'conference_paper'
  | 'preprint'
  | 'report'
  | 'webpage'
  | 'thesis'
  | 'dataset'
  | 'other';

export type OutputGenre =
  | 'essay'
  | 'literature_review'
  | 'research_report'
  | 'debate_brief'
  | 'annotated_bibliography';

export type VerdictLabel =
  | 'supported'
  | 'leaning_supported'
  | 'contested'
  | 'leaning_opposed'
  | 'opposed'
  | 'insufficient';

export type DebateStatus = 'queued' | 'running' | 'completed' | 'failed';

export type KeyProvider = 'openai' | 'anthropic' | 'ollama' | 'custom';

export type SearchProviderName = 'openalex' | 'crossref' | 'semantic_scholar' | 'arxiv';

export interface Author {
  family: string;
  given?: string | null;
}

export interface ProjectSettings {
  citationStyle: 'harvard';
  outputGenre: OutputGenre;
  language: 'en';
  debaterCount: number;
  minSources: number;
  debateRounds: number;
  autoSearch: boolean;
  strictSourceMinimum: boolean;
  llmApiKeyId: string | null;
  llmModel: string | null;
}

export interface ProjectSettingsPatch {
  citationStyle?: 'harvard';
  outputGenre?: OutputGenre;
  language?: 'en';
  debaterCount?: number;
  minSources?: number;
  debateRounds?: number;
  autoSearch?: boolean;
  strictSourceMinimum?: boolean;
  llmApiKeyId?: string | null;
  llmModel?: string | null;
}

export interface Project {
  id: string;
  title: string;
  researchQuestion: string | null;
  subject: string | null;
  citationStyle: string;
  outputGenre: OutputGenre;
  language: string;
  status: string;
  settings: ProjectSettings;
  sourceCount: number;
  debateCount: number;
  createdAt: string;
  updatedAt: string;
}

export interface ProjectList {
  items: Project[];
  total: number;
}

export interface Source {
  id: string;
  projectId: string;
  title: string;
  authors: Author[];
  year: number | null;
  doi: string | null;
  url: string | null;
  venue: string | null;
  abstract: string | null;
  sourceType: SourceType;
  provider: string | null;
  citedByCount: number | null;
  hasFullText: boolean;
  chunkCount: number;
  createdAt: string;
}

export interface SourceList {
  items: Source[];
  total: number;
  page: number;
  limit: number;
}

export interface SearchResult {
  title: string;
  authors: Author[];
  year: number | null;
  doi: string | null;
  url: string | null;
  venue: string | null;
  abstract: string | null;
  sourceType: SourceType;
  provider: string;
  citedByCount: number | null;
  extra: Record<string, unknown>;
}

export interface SearchWarning {
  provider: string;
  message: string;
}

export interface SourceSearchResponse {
  query: string;
  results: SearchResult[];
  warnings: SearchWarning[];
  searchedAt: string;
}

export interface IngestResult {
  documentId: string;
  sourceId: string;
  pageCount: number | null;
  chunkCount: number;
  embeddingModel: string | null;
  warnings: string[];
}

export interface ImportResult {
  source: Source;
  ingest: IngestResult;
}

export interface DocumentItem {
  id: string;
  sourceId: string;
  filename: string | null;
  mimeType: string | null;
  pageCount: number | null;
  chunkCount: number;
  createdAt: string;
}

export interface DocumentList {
  items: DocumentItem[];
  total: number;
}

export interface CitationRef {
  marker: string;
  sourceId: string;
  title: string;
  reference: string;
  page: number | null;
}

export interface Passage {
  sourceId: string;
  sourceTitle: string;
  page: number | null;
  text: string;
  score: number;
}

export interface AskResponse {
  answer: string;
  mode: 'llm' | 'extractive';
  citations: CitationRef[];
  passages: Passage[];
  warnings: string[];
  grounded: boolean;
}

export interface DebateVerdict {
  verdict: VerdictLabel;
  confidence: number;
  summary: string;
  agreements: string[];
  disagreements: string[];
  evidenceGaps: string[];
  dissent: string;
  whatWouldChange: string[];
}

export interface DebateCitation {
  marker: string;
  sourceId: string | null;
  title: string | null;
  reference: string | null;
  page: number | null;
}

export interface DebateMessage {
  id: string;
  round: number;
  agentIndex: number;
  role: string;
  content: string;
  citations: DebateCitation[];
  createdAt: string;
}

export interface DebateRun {
  id: string;
  projectId: string;
  question: string;
  status: DebateStatus;
  config: ProjectSettings;
  verdict: DebateVerdict | null;
  error: string | null;
  createdAt: string;
  startedAt: string | null;
  completedAt: string | null;
}

export interface Job {
  id: string;
  type: string;
  status: string;
  result: Record<string, unknown> | null;
  error: string | null;
  createdAt: string;
  startedAt: string | null;
  completedAt: string | null;
}

export interface DebateDetail extends DebateRun {
  messages: DebateMessage[];
  job: Job | null;
}

export interface DebateListItem {
  id: string;
  question: string;
  status: string;
  createdAt: string;
  completedAt: string | null;
}

export interface DebateList {
  items: DebateListItem[];
  total: number;
}

export interface DebateCreateResult {
  runId: string;
  jobId: string;
  status: string;
  sourceCount: number;
  warnings: string[];
}

export interface ApiKey {
  id: string;
  provider: string;
  label: string;
  baseUrl: string | null;
  model: string | null;
  maskedKey: string;
  createdAt: string;
  lastUsedAt: string | null;
}

export interface ApiKeyList {
  items: ApiKey[];
}

export interface User {
  id: string;
  email: string;
  name: string;
  role: 'user' | 'admin';
  plan: 'free' | 'pro' | 'team';
  status: 'active' | 'suspended';
  createdAt: string;
}

export interface MeResponse {
  user: User;
  localMode: boolean;
}

export interface HealthResponse {
  status: string;
  version: string;
  localMode: boolean;
}

export interface LibraryDocument {
  id: string;
  projectId: string;
  projectTitle: string;
  sourceTitle: string;
  filename: string | null;
  pageCount: number | null;
  chunkCount: number;
  createdAt: string;
}

export interface LibraryResponse {
  items: LibraryDocument[];
  total: number;
}

export interface LibraryStats {
  projects: number;
  sources: number;
  documents: number;
  chunks: number;
}

export interface RecallItem {
  projectId: string;
  projectTitle: string;
  documentId: string;
  filename: string | null;
  page: number | null;
  text: string;
  score: number;
}

export interface RecallResponse {
  query: string;
  items: RecallItem[];
}

export interface ManualSourceInput {
  title: string;
  authors: Author[];
  year: number | null;
  doi: string | null;
  url: string | null;
  venue: string | null;
  abstract: string | null;
  sourceType: SourceType;
  provider: string;
  extra: Record<string, unknown>;
}

export interface ProjectCreateInput {
  title: string;
  researchQuestion?: string | null;
  subject?: string | null;
  settings?: ProjectSettingsPatch;
}

export interface ProjectUpdateInput {
  title?: string;
  researchQuestion?: string | null;
  subject?: string | null;
  status?: 'active' | 'archived';
  settings?: ProjectSettingsPatch;
}

export interface ApiKeyCreateInput {
  provider: KeyProvider;
  label: string;
  apiKey: string;
  baseUrl?: string | null;
  model?: string | null;
}

export interface ExportFormat {
  id: 'md' | 'html' | 'docx' | 'bibtex';
  label: string;
  description: string;
  extension: string;
}
