'use client';

import { useState, useRef, useEffect, useCallback } from 'react';
import {
  streamQuestion, ChatResponse, Source, AgentMessage, QueryAnalysis, SearchResult,
  getSessionContext, clearServerSession, SessionContext, ConfidenceScore,
  createBookmark, Bookmark,
  AVAILABLE_SCHOLARS, DEFAULT_SELECTED_SCHOLARS, TafseerScholar,
  LANGUAGE_OPTIONS, DEFAULT_LANGUAGE, ResponseLanguage
} from '@/lib/api';
import AgentPanel from './AgentPanel';
import AnalysisPanel from './AnalysisPanel';
import ConfidenceDisplay from './ConfidenceDisplay';
import BookmarksPanel from './BookmarksPanel';
import HistoryPanel from './HistoryPanel';

interface Message {
  type: 'user' | 'assistant';
  content: string;
  sources?: Source[];
  confidence?: ConfidenceScore;
  query?: string;
  timestamp?: number;
}

interface ThinkingItem {
  id: string;
  agent: string;
  type: 'thinking' | 'message' | 'search_result';
  content: string;
  phase?: string;
  timestamp: number;
}

/* ── SVG Icon Components ── */
const Icons = {
  user: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M20 21v-2a4 4 0 00-4-4H8a4 4 0 00-4 4v2" />
      <circle cx="12" cy="7" r="4" />
    </svg>
  ),
  scholars: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2" />
      <circle cx="9" cy="7" r="4" />
      <path d="M23 21v-2a4 4 0 00-3-3.87" />
      <path d="M16 3.13a4 4 0 010 7.75" />
    </svg>
  ),
  bookmark: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M19 21l-7-5-7 5V5a2 2 0 012-2h10a2 2 0 012 2z" />
    </svg>
  ),
  send: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <line x1="22" y1="2" x2="11" y2="13" />
      <polygon points="22 2 15 22 11 13 2 9 22 2" />
    </svg>
  ),
  globe: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <line x1="2" y1="12" x2="22" y2="12" />
      <path d="M12 2a15.3 15.3 0 014 10 15.3 15.3 0 01-4 10 15.3 15.3 0 01-4-10 15.3 15.3 0 014-10z" />
    </svg>
  ),
  sun: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="5" />
      <line x1="12" y1="1" x2="12" y2="3" />
      <line x1="12" y1="21" x2="12" y2="23" />
      <line x1="4.22" y1="4.22" x2="5.64" y2="5.64" />
      <line x1="18.36" y1="18.36" x2="19.78" y2="19.78" />
      <line x1="1" y1="12" x2="3" y2="12" />
      <line x1="21" y1="12" x2="23" y2="12" />
      <line x1="4.22" y1="19.78" x2="5.64" y2="18.36" />
      <line x1="18.36" y1="5.64" x2="19.78" y2="4.22" />
    </svg>
  ),
  moon: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 12.79A9 9 0 1111.21 3 7 7 0 0021 12.79z" />
    </svg>
  ),
  refresh: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="23 4 23 10 17 10" />
      <path d="M20.49 15a9 9 0 11-2.12-9.36L23 10" />
    </svg>
  ),
  star: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 2L15.09 8.26L22 9.27L17 14.14L18.18 21.02L12 17.77L5.82 21.02L7 14.14L2 9.27L8.91 8.26L12 2Z" />
    </svg>
  ),
  book: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M4 19.5A2.5 2.5 0 016.5 17H20" />
      <path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z" />
    </svg>
  ),
  scroll: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" />
      <path d="M14 2v6h6" />
      <path d="M16 13H8" />
      <path d="M16 17H8" />
      <path d="M10 9H8" />
    </svg>
  ),
  library: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z" />
      <path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z" />
    </svg>
  ),
  search: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="11" cy="11" r="8" />
      <line x1="21" y1="21" x2="16.65" y2="16.65" />
    </svg>
  ),
  sparkle: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M12 3v18M5.636 5.636l12.728 12.728M3 12h18M5.636 18.364L18.364 5.636" />
    </svg>
  ),
  check: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <polyline points="20 6 9 17 4 12" />
    </svg>
  ),
  agents: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <rect x="2" y="3" width="20" height="14" rx="2" ry="2" />
      <line x1="8" y1="21" x2="16" y2="21" />
      <line x1="12" y1="17" x2="12" y2="21" />
    </svg>
  ),
  history: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <polyline points="12 6 12 12 16 14" />
    </svg>
  ),
  compass: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <circle cx="12" cy="12" r="10" />
      <polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" />
    </svg>
  ),
  chat: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" />
    </svg>
  ),
  sourceRef: (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
      <path d="M10 13a5 5 0 007.54.54l3-3a5 5 0 00-7.07-7.07l-1.72 1.71" />
      <path d="M14 11a5 5 0 00-7.54-.54l-3 3a5 5 0 007.07 7.07l1.71-1.71" />
    </svg>
  ),
};

const getSourceIcon = (type: string) => {
  switch (type) {
    case 'quran': return Icons.book;
    case 'hadith': return Icons.scroll;
    case 'tafseer': return Icons.library;
    case 'web': return Icons.globe;
    default: return Icons.sourceRef;
  }
};

/* ── Response Markdown Formatter ── */
function formatResponse(text: string): string {
  if (!text) return '';
  let html = text;

  // Escape HTML entities
  html = html.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');

  // Bold: **text** → highlighted bold
  html = html.replace(/\*\*(.+?)\*\*/g, '<strong class="res-bold">$1</strong>');

  // Process line by line for Arabic detection and translation
  const lines = html.split('\n');
  html = lines.map(line => {
    const trimmed = line.trim();
    if (!trimmed) return '<div class="res-spacer"></div>';

    // Detect Arabic-heavy lines (more than 40% Arabic chars)
    const arabicChars = (trimmed.match(/[\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF\u0621-\u064A]/g) || []).length;
    const totalChars = trimmed.replace(/\s/g, '').length;
    const isArabicLine = totalChars > 3 && arabicChars / totalChars > 0.4;

    // Translation line: starts with ( and contains — or - with reference
    const isTranslation = trimmed.startsWith('(') && (trimmed.includes('—') || trimmed.includes(' - '));

    // Disclaimer/warning line
    const isDisclaimer = trimmed.startsWith('⚠');

    // Verse/hadith reference badge: [surah:ayah] or [number]
    let processed = line;
    // Add badges for inline references like [2:187] or [30:17]
    processed = processed.replace(/\[(\d+:\d+)\]/g, '<span class="res-ref-badge">$1</span>');
    // Surah reference in text
    processed = processed.replace(/(?:Surah\s+)?(Al-[\w'-]+)\s+(\d+:\d+)/g,
      '<span class="res-ref-inline">$1 $2</span>');

    if (isArabicLine) {
      return `<div class="res-arabic" dir="rtl">${processed}</div>`;
    }
    if (isTranslation) {
      return `<div class="res-translation">${processed}</div>`;
    }
    if (isDisclaimer) {
      return `<div class="res-disclaimer">${processed}</div>`;
    }
    return `<div class="res-line">${processed}</div>`;
  }).join('');

  return html;
}

export default function ChatInterface() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [webSearch, setWebSearch] = useState(true);
  const [currentConversation, setCurrentConversation] = useState<AgentMessage[]>([]);
  const [currentAnalysis, setCurrentAnalysis] = useState<QueryAnalysis | null>(null);
  const [currentQuality, setCurrentQuality] = useState('');
  const [sourcesCount, setSourcesCount] = useState(0);
  const [resultsCount, setResultsCount] = useState<{ quran: number; hadith: number; tafseer: number } | null>(null);

  const [thinkingItems, setThinkingItems] = useState<ThinkingItem[]>([]);
  const [currentAgent, setCurrentAgent] = useState<string>('');
  const [currentPhase, setCurrentPhase] = useState<string>('');
  const [streamingAnswer, setStreamingAnswer] = useState('');
  const [searchResults, setSearchResults] = useState<SearchResult[]>([]);

  const [sessionContext, setSessionContext] = useState<SessionContext | null>(null);
  const [suggestedQueries, setSuggestedQueries] = useState<string[]>([]);

  const [currentConfidence, setCurrentConfidence] = useState<ConfidenceScore | null>(null);
  const [bookmarkRefresh, setBookmarkRefresh] = useState(0);
  const [activePanel, setActivePanel] = useState<'agents' | 'bookmarks' | 'history'>('agents');

  const [theme, setTheme] = useState<'light' | 'dark'>('light');
  const [bookmarkSuccess, setBookmarkSuccess] = useState(false);
  const [expandedSource, setExpandedSource] = useState<string | null>(null);
  const [selectedScholars, setSelectedScholars] = useState<string[]>(DEFAULT_SELECTED_SCHOLARS);
  const [showScholarPanel, setShowScholarPanel] = useState(false);
  const [responseLanguage, setResponseLanguage] = useState<ResponseLanguage>(DEFAULT_LANGUAGE);

  const messagesEndRef = useRef<HTMLDivElement>(null);
  const thinkingIdRef = useRef(0);
  const inputRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const savedTheme = localStorage.getItem('quran-ai-theme') as 'light' | 'dark' | null;
    const prefersDark = window.matchMedia('(prefers-color-scheme: dark)').matches;
    const initialTheme = savedTheme || (prefersDark ? 'dark' : 'light');
    setTheme(initialTheme);
    document.documentElement.setAttribute('data-theme', initialTheme);

    const savedScholars = localStorage.getItem('quran-ai-scholars');
    if (savedScholars) {
      try {
        const parsed = JSON.parse(savedScholars);
        if (Array.isArray(parsed) && parsed.length > 0) {
          setSelectedScholars(parsed);
        }
      } catch {}
    }

    const savedLang = localStorage.getItem('quran-ai-language') as ResponseLanguage | null;
    if (savedLang && ['roman_urdu', 'urdu', 'english'].includes(savedLang)) {
      setResponseLanguage(savedLang);
    }
  }, []);

  const toggleTheme = useCallback(() => {
    const newTheme = theme === 'light' ? 'dark' : 'light';
    setTheme(newTheme);
    document.documentElement.setAttribute('data-theme', newTheme);
    localStorage.setItem('quran-ai-theme', newTheme);
  }, [theme]);

  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        inputRef.current?.focus();
      }
      if ((e.metaKey || e.ctrlKey) && e.shiftKey && e.key === 'L') {
        e.preventDefault();
        toggleTheme();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [toggleTheme]);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, loading, streamingAnswer]);

  const addThinkingItem = (agent: string, type: ThinkingItem['type'], content: string, phase?: string) => {
    const id = `thinking-${thinkingIdRef.current++}`;
    setThinkingItems(prev => [...prev, { id, agent, type, content, phase, timestamp: Date.now() }]);
  };

  const fetchSessionContext = async () => {
    try {
      const context = await getSessionContext();
      setSessionContext(context);
      if (context.suggested_queries && context.suggested_queries.length > 0) {
        setSuggestedQueries(context.suggested_queries);
      }
    } catch (error) {
      console.error('Failed to fetch session context:', error);
    }
  };

  const handleNewSession = async () => {
    try {
      await clearServerSession();
      setMessages([]);
      setCurrentConversation([]);
      setCurrentAnalysis(null);
      setCurrentQuality('');
      setSourcesCount(0);
      setResultsCount(null);
      setSessionContext(null);
      setSuggestedQueries([]);
    } catch (error) {
      console.error('Failed to clear session:', error);
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!input.trim() || loading) return;

    const userMessage = input.trim();
    setInput('');
    setMessages(prev => [...prev, { type: 'user', content: userMessage }]);
    setLoading(true);
    setCurrentConversation([]);
    setCurrentAnalysis(null);
    setCurrentQuality('');
    setSourcesCount(0);
    setResultsCount(null);
    setThinkingItems([]);
    setCurrentAgent('');
    setCurrentPhase('');
    setStreamingAnswer('');
    setSearchResults([]);

    try {
      await streamQuestion(userMessage, webSearch, {
        onAgentStart: (agent, message) => {
          setCurrentAgent(agent);
          addThinkingItem(agent, 'thinking', message);
          if (agent === 'Discussion') {
            setCurrentPhase('discussion');
          } else if (agent === 'Coordinator') {
            setCurrentPhase('analysis');
          }
        },
        onAgentThinking: (agent, thought) => {
          setCurrentAgent(agent);
          addThinkingItem(agent, 'thinking', thought);
        },
        onAgentMessage: (agent, message, phase) => {
          setCurrentAgent(agent);
          setCurrentPhase(phase);
          addThinkingItem(agent, 'message', message, phase);
          setCurrentConversation(prev => [...prev, { agent, message }]);
        },
        onSearchStart: (sources) => {
          setCurrentPhase('search');
          addThinkingItem('SearchCoordinator', 'thinking', `Searching: ${sources.join(', ')}`);
        },
        onSearchResult: (result) => {
          setSearchResults(prev => [...prev, result]);
          addThinkingItem('SearchCoordinator', 'search_result',
            `Found: ${result.reference} (${(result.score * 100).toFixed(0)}%)`);
        },
        onSynthesisStart: () => {
          setCurrentPhase('synthesis');
          setCurrentAgent('Synthesizer');
          addThinkingItem('Synthesizer', 'thinking', 'Generating comprehensive answer...');
        },
        onSynthesisChunk: (content) => {
          setStreamingAnswer(prev => prev + content);
        },
        onComplete: (data) => {
          const confidence = (data as any).confidence as ConfidenceScore | undefined;
          setMessages(prev => [
            ...prev,
            {
              type: 'assistant',
              content: data.answer,
              sources: data.sources,
              confidence: confidence,
              query: userMessage,
            },
          ]);
          setCurrentQuality(data.search_quality);
          setSourcesCount(data.sources.length);
          setResultsCount(data.results_count);
          setCurrentConfidence(confidence || null);
          setLoading(false);
          setStreamingAnswer('');
          setCurrentPhase('complete');
          fetchSessionContext();
        },
        onError: (message) => {
          setMessages(prev => [
            ...prev,
            { type: 'assistant', content: `Error: ${message}` },
          ]);
          setLoading(false);
        },
      }, selectedScholars, responseLanguage);
    } catch (error) {
      setMessages(prev => [
        ...prev,
        { type: 'assistant', content: 'Maaf karein, kuch masla ho gaya. Baray karam dobara koshish karein.' },
      ]);
      setLoading(false);
    }
  };

  const toggleScholar = (slug: string) => {
    setSelectedScholars(prev => {
      const next = prev.includes(slug)
        ? prev.filter(s => s !== slug)
        : [...prev, slug];
      // Ensure at least one scholar is selected
      if (next.length === 0) return prev;
      localStorage.setItem('quran-ai-scholars', JSON.stringify(next));
      return next;
    });
  };

  const handleSuggestion = (text: string) => {
    setInput(text);
  };

  const handleBookmark = async (msg: Message) => {
    if (!msg.sources || msg.type !== 'assistant') return;
    try {
      await createBookmark({
        query: msg.query || 'Question',
        answer: msg.content,
        sources: msg.sources,
        topic: sessionContext?.context?.last_topic || undefined,
        confidence_score: msg.confidence?.overall,
        search_quality: currentQuality,
      });
      setBookmarkRefresh(prev => prev + 1);
      setBookmarkSuccess(true);
      setTimeout(() => setBookmarkSuccess(false), 2000);
    } catch (err) {
      console.error('Failed to bookmark:', err);
    }
  };

  const suggestions = [
    'Sabr ke baare mein batao',
    'Namaz ki ahmiyat kya hai?',
    'Roza ka sawab kya hai?',
    'Zakat kispar farz hai?',
  ];

  return (
    <div className="main-layout">
      {/* Main Chat */}
      <div className="chat-container">
        <div className="messages">
          {messages.length === 0 && !loading ? (
            <div className="welcome-message">
              <div className="welcome-icon">
                {Icons.star}
              </div>
              <h3>Assalamu Alaikum</h3>
              <p>
                Qur'an, Hadith aur Tafseer ke baare mein koi bhi sawal poochein.
                Hamare AI scholars mil kar aap ke liye comprehensive jawab dhoondhenge.
              </p>
              <div className="agent-intro">
                <h4>
                  {Icons.chat}
                  Live AI Scholar Discussion
                </h4>
                <p className="agent-intro-text">Watch scholars think and collaborate in real-time</p>
                <div className="agent-badges">
                  <span className="agent-badge coordinator">
                    {Icons.compass}
                    Coordinator
                  </span>
                  <span className="agent-badge quran">
                    {Icons.book}
                    Quran Scholar
                  </span>
                  <span className="agent-badge hadith">
                    {Icons.scroll}
                    Hadith Scholar
                  </span>
                  <span className="agent-badge tafseer">
                    {Icons.library}
                    Tafseer Scholar
                  </span>
                </div>
              </div>
              <div className="welcome-suggestions">
                {suggestions.map((s, i) => (
                  <button
                    key={i}
                    className="suggestion"
                    onClick={() => handleSuggestion(s)}
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <>
              {messages.map((msg, i) => (
                <div key={i} className={`message ${msg.type}`}>
                  {msg.type === 'user' ? (
                    <div className="message-bubble">
                      <div className="message-label">{Icons.user} You</div>
                      <div className="message-content">{msg.content}</div>
                    </div>
                  ) : (
                    <div className="message-bubble">
                      <div className="message-header">
                        <div className="message-label">{Icons.scholars} AI Scholars</div>
                        <div className="message-actions">
                          {msg.confidence && (
                            <ConfidenceDisplay confidence={msg.confidence} compact />
                          )}
                          <button
                            className="bookmark-btn"
                            onClick={() => handleBookmark(msg)}
                            title="Bookmark this answer"
                          >
                            {Icons.bookmark}
                          </button>
                        </div>
                      </div>
                      <div className="message-content formatted-response" dangerouslySetInnerHTML={{ __html: formatResponse(msg.content) }} />
                      {msg.sources && msg.sources.length > 0 && (
                        <div className="sources-panel">
                          <h4>{Icons.sourceRef} Sources ({msg.sources.length})</h4>
                          <div className="source-tags">
                            {msg.sources.map((source, j) => {
                              const sourceKey = `${i}-${j}`;
                              const isExpanded = expandedSource === sourceKey;
                              return (
                                <div key={j} className="source-tag-wrapper">
                                  <span
                                    className={`source-tag ${source.type} ${isExpanded ? 'active' : ''}`}
                                    onClick={() => setExpandedSource(isExpanded ? null : sourceKey)}
                                    style={{ cursor: 'pointer' }}
                                  >
                                    {getSourceIcon(source.type)}
                                    {source.reference}
                                    {source.score > 0 && (
                                      <span className="source-score">
                                        {(source.score * 100).toFixed(0)}%
                                      </span>
                                    )}
                                    <span
                                      className={`source-usage-dot ${source.used_in_response ? 'used' : 'unused'}`}
                                      title={source.used_in_response ? 'Used in response' : 'Not used in response'}
                                    />
                                  </span>
                                  {isExpanded && (
                                    <div className="source-detail">
                                      {source.type === 'quran' && (
                                        <>
                                          {source.arabic_text && (
                                            <p className="source-detail-arabic">{source.arabic_text}</p>
                                          )}
                                          {source.urdu_translation && (
                                            <p className="source-detail-translation">{source.urdu_translation}</p>
                                          )}
                                          {!source.arabic_text && !source.urdu_translation && (
                                            <p className="source-detail-empty">No additional data available</p>
                                          )}
                                        </>
                                      )}
                                      {source.type === 'hadith' && (
                                        <>
                                          {source.chapter && (
                                            <p className="source-detail-chapter">Chapter: {source.chapter}</p>
                                          )}
                                          {source.arabic_text && (
                                            <p className="source-detail-arabic">{source.arabic_text}</p>
                                          )}
                                          {source.text && (
                                            <p className="source-detail-text">{source.text}</p>
                                          )}
                                          {!source.text && !source.arabic_text && (
                                            <p className="source-detail-empty">No additional data available</p>
                                          )}
                                        </>
                                      )}
                                      {source.type === 'tafseer' && (
                                        <>
                                          {source.scholar && (
                                            <p className="source-detail-scholar">Scholar: {source.scholar}</p>
                                          )}
                                          {source.text && (
                                            <p className="source-detail-text">{source.text}</p>
                                          )}
                                          {!source.text && (
                                            <p className="source-detail-empty">No additional data available</p>
                                          )}
                                        </>
                                      )}
                                    </div>
                                  )}
                                </div>
                              );
                            })}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              ))}
              {loading && (
                <div className="message assistant">
                  <div className="streaming-state">
                    {streamingAnswer ? (
                      <div className="streaming-answer">
                        <div className="message-label">{Icons.scholars} AI Scholars</div>
                        <div className="message-content streaming formatted-response">
                          <span dangerouslySetInnerHTML={{ __html: formatResponse(streamingAnswer) }} />
                          <span className="typing-cursor">|</span>
                        </div>
                      </div>
                    ) : (
                      <div className="loading-state">
                        <div className="loading-spinner"></div>
                        <div className="loading-text">
                          {currentAgent && `${currentAgent} is working...`}
                        </div>
                        <div className="loading-phase">
                          {currentPhase === 'analysis' && <>{Icons.search} Analyzing question...</>}
                          {currentPhase === 'discussion' && <>{Icons.chat} Scholars discussing...</>}
                          {currentPhase === 'search' && <>{Icons.search} Searching sources...</>}
                          {currentPhase === 'synthesis' && <>{Icons.sparkle} Creating answer...</>}
                        </div>
                      </div>
                    )}
                  </div>
                </div>
              )}
            </>
          )}
          <div ref={messagesEndRef} />
        </div>

        <div className="input-area">
          {suggestedQueries.length > 0 && messages.length > 0 && !loading && (
            <div className="follow-up-suggestions">
              <span className="follow-up-label">Follow-up</span>
              {suggestedQueries.slice(0, 3).map((q, i) => (
                <button
                  key={i}
                  className="follow-up-btn"
                  onClick={() => handleSuggestion(q)}
                >
                  {q}
                </button>
              ))}
            </div>
          )}

          <div className="input-options">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
              <label className="toggle-switch">
                <input
                  type="checkbox"
                  checked={webSearch}
                  onChange={(e) => setWebSearch(e.target.checked)}
                />
                {Icons.globe}
                <span>Web Search</span>
              </label>
              <div className="scholar-selector-wrapper">
                <button
                  className={`scholar-toggle-btn ${showScholarPanel ? 'active' : ''}`}
                  onClick={() => setShowScholarPanel(prev => !prev)}
                  title="Select Maulana / Scholars"
                >
                  {Icons.library}
                  <span>Maulana ({selectedScholars.length})</span>
                </button>
                {showScholarPanel && (
                  <div className="scholar-dropdown">
                    <div className="scholar-dropdown-header">Maulana Selection</div>
                    {AVAILABLE_SCHOLARS.map((scholar) => (
                      <label key={scholar.slug} className="scholar-option">
                        <input
                          type="checkbox"
                          checked={selectedScholars.includes(scholar.slug)}
                          onChange={() => toggleScholar(scholar.slug)}
                        />
                        <span className="scholar-option-name">{scholar.name}</span>
                        <span className="scholar-option-lang">{scholar.language}</span>
                      </label>
                    ))}
                  </div>
                )}
              </div>
              <div className="lang-selector">
                {LANGUAGE_OPTIONS.map((opt) => (
                  <button
                    key={opt.value}
                    type="button"
                    className={`lang-btn${responseLanguage === opt.value ? ' active' : ''}`}
                    onClick={() => {
                      setResponseLanguage(opt.value);
                      localStorage.setItem('quran-ai-language', opt.value);
                    }}
                    title={`Response in ${opt.label}`}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
              <button
                className="theme-toggle-btn"
                onClick={toggleTheme}
                title={`Switch to ${theme === 'light' ? 'dark' : 'light'} mode`}
              >
                {theme === 'light' ? Icons.moon : Icons.sun}
              </button>
            </div>
            {messages.length > 0 && (
              <button className="new-session-btn" onClick={handleNewSession}>
                {Icons.refresh}
                New Session
              </button>
            )}
          </div>
          <form onSubmit={handleSubmit} className="input-wrapper">
            <input
              ref={inputRef}
              type="text"
              value={input}
              onChange={e => setInput(e.target.value)}
              placeholder="Apna sawal Roman Urdu mein likhein..."
              disabled={loading}
            />
            <button type="submit" disabled={loading || !input.trim()}>
              {loading ? (
                <>
                  <div className="loading-spinner" style={{ width: 14, height: 14, borderWidth: 2 }}></div>
                  Processing
                </>
              ) : (
                <>
                  {Icons.send}
                  Send
                </>
              )}
            </button>
          </form>
        </div>

        {bookmarkSuccess && (
          <div className="toast-notification">
            {Icons.check}
            Bookmark saved
          </div>
        )}
      </div>

      {/* Sidebar */}
      <div className="sidebar">
        <div className="sidebar-tabs">
          <button
            className={`sidebar-tab ${activePanel === 'agents' ? 'active' : ''}`}
            onClick={() => setActivePanel('agents')}
          >
            {Icons.agents}
            Agents
          </button>
          <button
            className={`sidebar-tab ${activePanel === 'bookmarks' ? 'active' : ''}`}
            onClick={() => setActivePanel('bookmarks')}
          >
            {Icons.bookmark}
            Bookmarks
          </button>
          <button
            className={`sidebar-tab ${activePanel === 'history' ? 'active' : ''}`}
            onClick={() => setActivePanel('history')}
          >
            {Icons.history}
            History
          </button>
        </div>

        {activePanel === 'agents' && (
          <>
            <AgentPanel
              conversation={currentConversation}
              isLoading={loading}
              thinkingItems={thinkingItems}
              currentAgent={currentAgent}
              currentPhase={currentPhase}
              searchResults={searchResults}
            />
            <AnalysisPanel
              analysis={currentAnalysis}
              quality={currentQuality}
              sourcesCount={sourcesCount}
              resultsCount={resultsCount}
              confidence={currentConfidence}
            />
          </>
        )}

        {activePanel === 'bookmarks' && (
          <BookmarksPanel
            refreshTrigger={bookmarkRefresh}
            onSelectBookmark={(bookmark) => {
              setMessages(prev => [
                ...prev,
                { type: 'user', content: bookmark.query },
                {
                  type: 'assistant',
                  content: bookmark.answer,
                  sources: bookmark.sources,
                  query: bookmark.query,
                }
              ]);
            }}
          />
        )}

        {activePanel === 'history' && (
          <HistoryPanel
            refreshTrigger={bookmarkRefresh}
            onSelectQuery={(query) => setInput(query)}
          />
        )}
      </div>
    </div>
  );
}
