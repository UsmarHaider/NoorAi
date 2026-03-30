const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

// ============ Scholar Selection ============

export interface TafseerScholar {
  slug: string;
  name: string;
  language: 'urdu' | 'english';
}

export const AVAILABLE_SCHOLARS: TafseerScholar[] = [
  { slug: 'bayan_ul_quran', name: 'Dr. Israr Ahmed', language: 'urdu' },
  { slug: 'maariful_quran', name: 'Mufti Muhammad Shafi', language: 'english' },
  { slug: 'tafsir_as_sadi', name: 'Shaykh Abdur-Rahman as-Sa\'di', language: 'urdu' },
  { slug: 'fi_zilal_quran', name: 'Syed Qutb', language: 'urdu' },
  { slug: 'ibn_kathir', name: 'Ibn Kathir', language: 'english' },
];

export const DEFAULT_SELECTED_SCHOLARS = ['bayan_ul_quran'];

// ============ Language Selection ============

export type ResponseLanguage = 'roman_urdu' | 'urdu' | 'english';

export const LANGUAGE_OPTIONS: { value: ResponseLanguage; label: string }[] = [
  { value: 'roman_urdu', label: 'Roman Urdu' },
  { value: 'urdu', label: 'اردو' },
  { value: 'english', label: 'English' },
];

export const DEFAULT_LANGUAGE: ResponseLanguage = 'roman_urdu';

export interface Source {
  type: string;
  reference: string;
  score: number;
  used_in_response?: boolean;
  // Quran fields
  arabic_text?: string;
  urdu_translation?: string;
  surah_name?: string;
  surah_number?: string;
  ayah_number?: string;
  // Hadith fields
  text?: string;
  book?: string;
  hadith_number?: string;
  chapter?: string;
  // Tafseer fields
  scholar?: string;
  verse_key?: string;
}

export interface AgentMessage {
  agent: string;
  message: string;
}

export interface QueryAnalysis {
  intent: string;
  topic: string;
  keywords: {
    urdu: string[];
    english: string[];
    arabic: string[];
  };
}

export interface ConfidenceScore {
  overall: number;
  tier: 'high' | 'medium' | 'low';
  breakdown: {
    intent: number;
    search: number;
    citation: number;
    coverage: number;
    authority: number;
  };
  warnings: string[];
  explanation: string;
}

export interface ChatResponse {
  answer: string;
  sources: Source[];
  conversation: AgentMessage[];
  search_quality: string;
  confidence?: ConfidenceScore;
  query_analysis: QueryAnalysis;
}

// Session ID for conversation continuity
let currentSessionId: string | null = null;

export function getSessionId(): string {
  if (!currentSessionId) {
    currentSessionId = `session_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
  }
  return currentSessionId;
}

export function clearSession(): void {
  currentSessionId = null;
}

export async function sendQuestion(
  question: string,
  includeWebSearch: boolean = true,
  selectedScholars: string[] = DEFAULT_SELECTED_SCHOLARS,
  responseLanguage: ResponseLanguage = DEFAULT_LANGUAGE
): Promise<ChatResponse> {
  const response = await fetch(`${API_BASE}/api/chat`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      question,
      include_web_search: includeWebSearch,
      session_id: getSessionId(),
      selected_scholars: selectedScholars,
      response_language: responseLanguage,
    }),
  });

  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }

  return response.json();
}

// ============ Streaming Types ============

export interface StreamEvent {
  event: string;
  data: any;
}

export interface AgentThinking {
  agent: string;
  thought: string;
}

export interface SearchResult {
  type: string;
  reference: string;
  score: number;
}

export type StreamEventHandler = {
  onAgentStart?: (agent: string, message: string) => void;
  onAgentThinking?: (agent: string, thought: string) => void;
  onAgentMessage?: (agent: string, message: string, phase: string) => void;
  onSearchStart?: (sources: string[]) => void;
  onSearchResult?: (result: SearchResult) => void;
  onSynthesisStart?: () => void;
  onSynthesisChunk?: (content: string) => void;
  onComplete?: (data: ChatResponse & { results_count: any }) => void;
  onError?: (message: string) => void;
};

// ============ Streaming API Function ============

export async function streamQuestion(
  question: string,
  includeWebSearch: boolean = true,
  handlers: StreamEventHandler,
  selectedScholars: string[] = DEFAULT_SELECTED_SCHOLARS,
  responseLanguage: ResponseLanguage = DEFAULT_LANGUAGE
): Promise<void> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
    },
    body: JSON.stringify({
      question,
      include_web_search: includeWebSearch,
      session_id: getSessionId(),
      selected_scholars: selectedScholars,
      response_language: responseLanguage,
    }),
  });

  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }

  const reader = response.body?.getReader();
  if (!reader) {
    throw new Error('No response body');
  }

  const decoder = new TextDecoder();
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split('\n');
    buffer = lines.pop() || '';

    let currentEvent = '';
    let currentData = '';

    for (const line of lines) {
      if (line.startsWith('event: ')) {
        currentEvent = line.slice(7);
      } else if (line.startsWith('data: ')) {
        currentData = line.slice(6);

        if (currentEvent && currentData) {
          try {
            const data = JSON.parse(currentData);

            switch (currentEvent) {
              case 'agent_start':
                handlers.onAgentStart?.(data.agent, data.message);
                break;
              case 'agent_thinking':
                handlers.onAgentThinking?.(data.agent, data.thought);
                break;
              case 'agent_message':
                handlers.onAgentMessage?.(data.agent, data.message, data.phase);
                break;
              case 'search_start':
                handlers.onSearchStart?.(data.sources);
                break;
              case 'search_result':
                handlers.onSearchResult?.(data);
                break;
              case 'synthesis_start':
                handlers.onSynthesisStart?.();
                break;
              case 'synthesis_chunk':
                handlers.onSynthesisChunk?.(data.content);
                break;
              case 'complete':
                handlers.onComplete?.({
                  answer: data.answer,
                  sources: data.sources,
                  conversation: [],
                  search_quality: data.search_quality,
                  confidence: data.confidence,
                  query_analysis: { intent: '', topic: '', keywords: { urdu: [], english: [], arabic: [] } },
                  results_count: data.results_count
                });
                break;
              case 'error':
                handlers.onError?.(data.message);
                break;
            }
          } catch (e) {
            console.error('Failed to parse SSE data:', e);
          }

          currentEvent = '';
          currentData = '';
        }
      }
    }
  }
}

export async function checkHealth(): Promise<boolean> {
  try {
    const response = await fetch(`${API_BASE}/api/health`);
    return response.ok;
  } catch {
    return false;
  }
}

// ============ Admin API Types ============

export interface DataSourceStats {
  id: string;
  name: string;
  type: 'quran' | 'hadith' | 'tafseer';
  count: number;
  status: 'loaded' | 'pending' | 'error';
  last_updated: string;
}

export interface StatsResponse {
  quran_count: number;
  hadith_count: number;
  tafseer_count: number;
  total_vectors: number;
  data_sources: DataSourceStats[];
}

export interface SystemStatus {
  api_status: string;
  pinecone_status: string;
  openai_status: string;
}

export interface UploadResponse {
  success: boolean;
  message: string;
  records_processed?: number;
  task_id?: string;
}

export interface TaskStatus {
  status: string;
  processed?: number;
  total?: number;
  error?: string;
}

// ============ Admin API Functions ============

export async function getStats(): Promise<StatsResponse> {
  const response = await fetch(`${API_BASE}/api/admin/stats`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

export async function getSystemStatus(): Promise<SystemStatus> {
  const response = await fetch(`${API_BASE}/api/admin/status`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

export async function uploadData(
  file: File,
  dataType: string,
  sourceName?: string
): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('data_type', dataType);
  if (sourceName) {
    formData.append('source_name', sourceName);
  }

  const response = await fetch(`${API_BASE}/api/admin/upload`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    throw new Error(`Upload failed: ${response.status}`);
  }
  return response.json();
}

export async function downloadFromUrl(
  url: string,
  dataType: string,
  sourceName?: string
): Promise<UploadResponse> {
  const formData = new FormData();
  formData.append('url', url);
  formData.append('data_type', dataType);
  if (sourceName) {
    formData.append('source_name', sourceName);
  }

  const response = await fetch(`${API_BASE}/api/admin/download`, {
    method: 'POST',
    body: formData,
  });

  if (!response.ok) {
    throw new Error(`Download failed: ${response.status}`);
  }
  return response.json();
}

export async function getTaskStatus(taskId: string): Promise<TaskStatus> {
  const response = await fetch(`${API_BASE}/api/admin/task/${taskId}`);
  if (!response.ok) {
    throw new Error(`Task not found: ${response.status}`);
  }
  return response.json();
}

export async function deleteSource(sourceId: string): Promise<{ success: boolean; message: string }> {
  const response = await fetch(`${API_BASE}/api/admin/source/${sourceId}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    throw new Error(`Delete failed: ${response.status}`);
  }
  return response.json();
}

export async function refreshIndex(): Promise<{ success: boolean; message: string; total_vectors: number }> {
  const response = await fetch(`${API_BASE}/api/admin/refresh-index`, {
    method: 'POST',
  });
  if (!response.ok) {
    throw new Error(`Refresh failed: ${response.status}`);
  }
  return response.json();
}

// ============ Scholar Comparison API ============

export interface ScholarInfo {
  name: string;
  full_name: string;
  era: string;
  methodology: string;
  specialty: string;
  language: string;
}

export interface TafseerComparison {
  verse_key: string;
  scholars: {
    [scholar: string]: {
      text: string;
      chunks_count: number;
      scholar_info: ScholarInfo | null;
    };
  };
  available_count: number;
  found_scholars: string[];
}

export async function getScholars(): Promise<{ scholars: ScholarInfo[] }> {
  const response = await fetch(`${API_BASE}/api/scholars`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

export async function compareTafseer(verseKey: string, scholars?: string[]): Promise<TafseerComparison> {
  const scholarsParam = scholars ? `?scholars=${scholars.join(',')}` : '';
  const response = await fetch(`${API_BASE}/api/tafseer/compare/${verseKey}${scholarsParam}`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

// ============ Audio API ============

export interface ReciterInfo {
  key: string;
  id: number;
  name: string;
  style: string;
  origin: string;
}

export interface VerseAudio {
  verse_key: string;
  primary_url: string;
  alternative_url: string;
  reciter: ReciterInfo;
  quality: number;
}

export async function getReciters(): Promise<{ reciters: ReciterInfo[] }> {
  const response = await fetch(`${API_BASE}/api/reciters`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

export async function getVerseAudio(surah: number, ayah: number, reciter: string = 'mishary'): Promise<VerseAudio> {
  const response = await fetch(`${API_BASE}/api/audio/verse/${surah}/${ayah}?reciter=${reciter}`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

// ============ Session Context API ============

export interface SessionContext {
  session_id: string;
  turns_count: number;
  context: {
    last_topic: string | null;
    mentioned_verses: string[];
    mentioned_hadiths: string[];
    mentioned_scholars: string[];
  };
  suggested_queries: string[];
  is_active: boolean;
}

export async function getSessionContext(): Promise<SessionContext> {
  const response = await fetch(`${API_BASE}/api/session/${getSessionId()}/context`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

export async function clearServerSession(): Promise<void> {
  await fetch(`${API_BASE}/api/session/${getSessionId()}`, {
    method: 'DELETE',
  });
  clearSession();
}

// ============ Metrics API ============

export interface SearchMetrics {
  total_searches: number;
  successful_searches: number;
  failed_searches: number;
  avg_response_time: number;
  source_distribution: {
    quran: number;
    hadith: number;
    tafseer: number;
  };
  cache_hit_rate: number;
  success_rate: number;
}

export async function getMetrics(): Promise<SearchMetrics> {
  const response = await fetch(`${API_BASE}/api/metrics`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

// ============ User ID Management ============

let currentUserId: string | null = null;

export function getUserId(): string {
  if (!currentUserId) {
    // Check localStorage first
    if (typeof window !== 'undefined') {
      currentUserId = localStorage.getItem('quran_ai_user_id');
    }
    if (!currentUserId) {
      currentUserId = `user_${Date.now()}_${Math.random().toString(36).substr(2, 9)}`;
      if (typeof window !== 'undefined') {
        localStorage.setItem('quran_ai_user_id', currentUserId);
      }
    }
  }
  return currentUserId;
}

// ============ Bookmark Types ============

export interface Bookmark {
  id: number;
  query: string;
  answer: string;
  sources: Source[];
  topic: string | null;
  tags: string[];
  notes: string | null;
  confidence_score: number | null;
  search_quality: string | null;
  created_at: string;
}

export interface BookmarkCreate {
  query: string;
  answer: string;
  sources: Source[];
  topic?: string;
  tags?: string[];
  notes?: string;
  confidence_score?: number;
  search_quality?: string;
}

// ============ History Types ============

export interface HistoryItem {
  id: number;
  query: string;
  topic: string | null;
  intent: string | null;
  answer_preview: string | null;
  sources_count: number | null;
  confidence_score: number | null;
  created_at: string;
}

// ============ User Stats ============

export interface UserStats {
  exists: boolean;
  created_at: string | null;
  last_active: string | null;
  bookmarks_count: number;
  history_count: number;
  topics_explored: string[];
}

// ============ Bookmark API Functions ============

export async function createBookmark(bookmark: BookmarkCreate): Promise<Bookmark> {
  const response = await fetch(`${API_BASE}/api/user/${getUserId()}/bookmarks`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(bookmark),
  });
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

export async function getBookmarks(tag?: string): Promise<Bookmark[]> {
  const params = tag ? `?tag=${encodeURIComponent(tag)}` : '';
  const response = await fetch(`${API_BASE}/api/user/${getUserId()}/bookmarks${params}`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

export async function deleteBookmark(bookmarkId: number): Promise<void> {
  const response = await fetch(`${API_BASE}/api/user/${getUserId()}/bookmarks/${bookmarkId}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
}

export async function updateBookmark(bookmarkId: number, update: { tags?: string[]; notes?: string }): Promise<Bookmark> {
  const response = await fetch(`${API_BASE}/api/user/${getUserId()}/bookmarks/${bookmarkId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(update),
  });
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

// ============ History API Functions ============

export async function getHistory(limit: number = 50): Promise<HistoryItem[]> {
  const response = await fetch(`${API_BASE}/api/user/${getUserId()}/history?limit=${limit}`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

export async function clearHistory(): Promise<void> {
  const response = await fetch(`${API_BASE}/api/user/${getUserId()}/history`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
}

// ============ User Stats API ============

export async function getUserStats(): Promise<UserStats> {
  const response = await fetch(`${API_BASE}/api/user/${getUserId()}/stats`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}

// ============ Cache Stats API ============

export interface CacheStats {
  embedding_cache: {
    size: number;
    maxsize: number;
    total_hits: number;
    total_misses: number;
    hit_rate: number;
  };
  search_cache: {
    size: number;
    maxsize: number;
    total_hits: number;
    total_misses: number;
    hit_rate: number;
  };
  response_cache: {
    size: number;
    maxsize: number;
    total_hits: number;
    total_misses: number;
    hit_rate: number;
  };
}

export async function getCacheStats(): Promise<CacheStats> {
  const response = await fetch(`${API_BASE}/api/cache/stats`);
  if (!response.ok) {
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}
