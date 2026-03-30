'use client';

import { useEffect, useRef } from 'react';
import { AgentMessage, SearchResult } from '@/lib/api';

interface ThinkingItem {
  id: string;
  agent: string;
  type: 'thinking' | 'message' | 'search_result';
  content: string;
  phase?: string;
  timestamp: number;
}

interface AgentPanelProps {
  conversation: AgentMessage[];
  isLoading?: boolean;
  thinkingItems?: ThinkingItem[];
  currentAgent?: string;
  currentPhase?: string;
  searchResults?: SearchResult[];
}

/* ── SVG Icons ── */
const IconSearch = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="11" cy="11" r="8" /><line x1="21" y1="21" x2="16.65" y2="16.65" />
  </svg>
);
const IconChat = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M21 15a2 2 0 01-2 2H7l-4 4V5a2 2 0 012-2h14a2 2 0 012 2z" />
  </svg>
);
const IconSparkle = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 3v18M5.636 5.636l12.728 12.728M3 12h18M5.636 18.364L18.364 5.636" />
  </svg>
);
const IconCheck = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="20 6 9 17 4 12" />
  </svg>
);
const IconCompass = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="10" /><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76" />
  </svg>
);
const IconBook = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M4 19.5A2.5 2.5 0 016.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z" />
  </svg>
);
const IconScroll = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" /><path d="M14 2v6h6" /><path d="M16 13H8" /><path d="M16 17H8" />
  </svg>
);
const IconLibrary = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z" /><path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z" />
  </svg>
);
const IconUsers = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M17 21v-2a4 4 0 00-4-4H5a4 4 0 00-4 4v2" /><circle cx="9" cy="7" r="4" /><path d="M23 21v-2a4 4 0 00-3-3.87" /><path d="M16 3.13a4 4 0 010 7.75" />
  </svg>
);
const IconBarChart = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <line x1="18" y1="20" x2="18" y2="10" /><line x1="12" y1="20" x2="12" y2="4" /><line x1="6" y1="20" x2="6" y2="14" />
  </svg>
);
const IconTarget = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="10" /><circle cx="12" cy="12" r="6" /><circle cx="12" cy="12" r="2" />
  </svg>
);

const agentInfo: Record<string, { icon: JSX.Element; color: string; role: string }> = {
  Coordinator: { icon: IconTarget, color: '#3d8f58', role: 'Discussion Lead' },
  Analyzer: { icon: IconSearch, color: '#3d8f58', role: 'Query Analysis' },
  QuranScholar: { icon: IconBook, color: '#3d8f58', role: 'Quran Expert' },
  HadithScholar: { icon: IconScroll, color: '#a8833a', role: 'Hadith Expert' },
  TafseerScholar: { icon: IconLibrary, color: '#6b3fa0', role: 'Tafseer Expert' },
  SearchCoordinator: { icon: IconSearch, color: '#3a6ba5', role: 'Search' },
  RelevanceFilter: { icon: IconCheck, color: '#2563eb', role: 'Relevance Check' },
  Synthesizer: { icon: IconSparkle, color: '#3d8f58', role: 'Answer Generation' },
  default: { icon: IconCompass, color: '#968b7d', role: 'Agent' },
};

const phaseInfo: Record<string, { icon: JSX.Element; label: string; color: string }> = {
  analysis: { icon: IconSearch, label: 'Analyzing Question', color: '#3d8f58' },
  discussion: { icon: IconChat, label: 'Scholar Discussion', color: '#3a6ba5' },
  search: { icon: IconSearch, label: 'Searching Sources', color: '#3a6ba5' },
  synthesis: { icon: IconSparkle, label: 'Creating Answer', color: '#3d8f58' },
  complete: { icon: IconCheck, label: 'Complete', color: '#3d8f58' },
};

const getAgentInfo = (agent: string) => {
  return agentInfo[agent] || agentInfo.default;
};

export default function AgentPanel({
  conversation,
  isLoading,
  thinkingItems = [],
  currentAgent = '',
  currentPhase = '',
  searchResults = []
}: AgentPanelProps) {
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [thinkingItems, searchResults]);

  const phase = phaseInfo[currentPhase] || { icon: IconCompass, label: 'Processing', color: '#968b7d' };

  // Show thinking items if we have any (both during loading AND after completion)
  const hasThinkingHistory = thinkingItems.length > 0;

  if (isLoading && hasThinkingHistory) {
    return (
      <div className="panel agent-panel live">
        <div className="panel-header">
          <span className="live-indicator">LIVE</span>
          <h3>Scholar Thinking</h3>
        </div>

        <div className="current-phase" style={{ borderColor: phase.color }}>
          <span className="phase-icon">{phase.icon}</span>
          <span className="phase-label">{phase.label}</span>
          {currentAgent && (
            <span className="current-agent" style={{ color: getAgentInfo(currentAgent).color }}>
              {currentAgent}
            </span>
          )}
        </div>

        <div className="panel-content thinking-stream" ref={scrollRef}>
          {thinkingItems.map((item) => {
            const info = getAgentInfo(item.agent);
            return (
              <div
                key={item.id}
                className={`thinking-item ${item.type}`}
                style={{ borderLeftColor: info.color }}
              >
                <div className="thinking-header">
                  {info.icon}
                  <span className="agent-name" style={{ color: info.color }}>
                    {item.agent}
                  </span>
                  {item.type === 'search_result' && (
                    <span className="result-badge">Found</span>
                  )}
                </div>
                <div className="thinking-content">
                  {item.content}
                </div>
              </div>
            );
          })}

          <div className="typing-indicator">
            <span></span>
            <span></span>
            <span></span>
          </div>
        </div>

        {searchResults.length > 0 && (
          <div className="search-summary">
            <h4>{IconBarChart} Found Sources</h4>
            <div className="search-counts">
              <span className="search-count quran">
                {IconBook} {searchResults.filter(r => r.type === 'quran').length} Quran
              </span>
              <span className="search-count hadith">
                {IconScroll} {searchResults.filter(r => r.type === 'hadith').length} Hadith
              </span>
              <span className="search-count tafseer">
                {IconLibrary} {searchResults.filter(r => r.type === 'tafseer').length} Tafseer
              </span>
            </div>
          </div>
        )}
      </div>
    );
  }

  // After loading completes: show full thinking history if available, otherwise show conversation
  if (hasThinkingHistory) {
    return (
      <div className="panel agent-panel">
        <div className="panel-header">
          {IconChat}
          <h3>Scholar Conversation</h3>
          <span className="count">{thinkingItems.length}</span>
        </div>
        <div className="panel-content thinking-stream" ref={scrollRef}>
          {thinkingItems.map((item) => {
            const info = getAgentInfo(item.agent);
            return (
              <div
                key={item.id}
                className={`thinking-item ${item.type}`}
                style={{ borderLeftColor: info.color }}
              >
                <div className="thinking-header">
                  {info.icon}
                  <span className="agent-name" style={{ color: info.color }}>
                    {item.agent}
                  </span>
                  {item.type === 'search_result' && (
                    <span className="result-badge">Found</span>
                  )}
                </div>
                <div className="thinking-content">
                  {item.content}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    );
  }

  return (
    <div className="panel agent-panel">
      <div className="panel-header">
        {IconChat}
        <h3>Scholar Conversation</h3>
        {conversation.length > 0 && (
          <span className="count">{conversation.length}</span>
        )}
      </div>
      <div className="panel-content">
        {conversation.length === 0 ? (
          <div className="empty-state">
            <div className="empty-state-icon">{IconUsers}</div>
            <p>Scholar conversation will appear here</p>
            <div className="empty-state-info">
              <p>When you ask a question, watch scholars:</p>
              <ul>
                <li>{IconTarget} Analyze your question</li>
                <li>{IconChat} Discuss different perspectives</li>
                <li>{IconSearch} Search Quran, Hadith & Tafseer</li>
                <li>{IconSparkle} Create comprehensive answer</li>
              </ul>
              <p className="live-hint">All thinking happens in real-time</p>
            </div>
          </div>
        ) : (
          <div className="agent-conversation">
            {conversation.map((msg, index) => {
              const info = getAgentInfo(msg.agent);
              return (
                <div
                  key={index}
                  className="agent-msg"
                  style={{ borderLeftColor: info.color }}
                >
                  <div className="agent-header">
                    {info.icon}
                    <span className="agent-name" style={{ color: info.color }}>
                      {msg.agent}
                    </span>
                    <span className="agent-role">{info.role}</span>
                  </div>
                  <div className="agent-text">
                    {msg.message}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
