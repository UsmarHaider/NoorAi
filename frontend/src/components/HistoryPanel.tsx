'use client';

import { useState, useEffect } from 'react';
import { HistoryItem, getHistory, clearHistory } from '@/lib/api';

interface HistoryPanelProps {
  onSelectQuery?: (query: string) => void;
  refreshTrigger?: number;
}

const IconClock = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="10" /><polyline points="12 6 12 12 16 14" />
  </svg>
);
const IconBook = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M4 19.5A2.5 2.5 0 016.5 17H20" /><path d="M6.5 2H20v20H6.5A2.5 2.5 0 014 19.5v-15A2.5 2.5 0 016.5 2z" />
  </svg>
);
const IconScroll = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M14 2H6a2 2 0 00-2 2v16a2 2 0 002 2h12a2 2 0 002-2V8z" /><path d="M14 2v6h6" />
  </svg>
);
const IconScale = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <line x1="12" y1="3" x2="12" y2="21" /><polyline points="8 8 4 12 8 16" /><polyline points="16 8 20 12 16 16" />
  </svg>
);
const IconLightbulb = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M9 18h6" /><path d="M10 22h4" /><path d="M15.09 14c.18-.98.65-1.74 1.41-2.5A4.65 4.65 0 0018 8 6 6 0 006 8c0 1 .23 2.23 1.5 3.5A4.61 4.61 0 018.91 14" />
  </svg>
);
const IconHelp = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="10" /><path d="M9.09 9a3 3 0 015.83 1c0 2-3 3-3 3" /><line x1="12" y1="17" x2="12.01" y2="17" />
  </svg>
);

export default function HistoryPanel({ onSelectQuery, refreshTrigger }: HistoryPanelProps) {
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchHistory = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await getHistory(20);
      setHistory(data);
    } catch (err) {
      setError('Failed to load history');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
  }, [refreshTrigger]);

  const handleClear = async () => {
    if (!confirm('Clear all search history?')) return;
    try {
      await clearHistory();
      setHistory([]);
    } catch (err) {
      console.error('Failed to clear history:', err);
    }
  };

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    const now = new Date();
    const diff = now.getTime() - date.getTime();
    const minutes = Math.floor(diff / 60000);
    const hours = Math.floor(diff / 3600000);
    const days = Math.floor(diff / 86400000);

    if (minutes < 1) return 'Just now';
    if (minutes < 60) return `${minutes}m ago`;
    if (hours < 24) return `${hours}h ago`;
    if (days < 7) return `${days}d ago`;
    return date.toLocaleDateString('en-US', { month: 'short', day: 'numeric' });
  };

  const getIntentIcon = (intent: string | null) => {
    switch (intent) {
      case 'verse_lookup': return IconBook;
      case 'hadith_lookup': return IconScroll;
      case 'ruling_question': return IconScale;
      case 'explanation': return IconLightbulb;
      case 'comparison': return IconScale;
      default: return IconHelp;
    }
  };

  if (loading) {
    return (
      <div className="history-panel">
        <div className="panel-header">
          <h3>{IconClock} History</h3>
        </div>
        <div className="panel-content">
          <div className="loading-state">
            <div className="loading-spinner"></div>
            <span>Loading history...</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="history-panel">
      <div className="panel-header">
        <h3>{IconClock} History</h3>
        {history.length > 0 && (
          <button className="clear-history-btn" onClick={handleClear} title="Clear history">
            Clear
          </button>
        )}
      </div>
      <div className="panel-content">
        {error && (
          <div className="error-message">
            {error}
            <button onClick={fetchHistory} className="retry-btn">Retry</button>
          </div>
        )}

        {history.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">{IconClock}</div>
            <p>No search history</p>
            <span className="empty-hint">Your recent searches will appear here</span>
          </div>
        ) : (
          <div className="history-list">
            {history.map((item) => (
              <div
                key={item.id}
                className="history-item"
                onClick={() => onSelectQuery?.(item.query)}
              >
                <div className="history-header">
                  <span className="history-intent" title={item.intent || 'Question'}>
                    {getIntentIcon(item.intent)}
                  </span>
                  <span className="history-query">{item.query}</span>
                </div>

                {item.answer_preview && (
                  <div className="history-preview">
                    {item.answer_preview.slice(0, 100)}...
                  </div>
                )}

                <div className="history-meta">
                  <span className="history-date">{formatDate(item.created_at)}</span>
                  {item.topic && (
                    <span className="history-topic">{item.topic}</span>
                  )}
                  {item.sources_count && (
                    <span className="history-sources">{item.sources_count} sources</span>
                  )}
                  {item.confidence_score && (
                    <span className={`history-confidence ${
                      item.confidence_score >= 0.75 ? 'high' :
                      item.confidence_score >= 0.5 ? 'medium' : 'low'
                    }`}>
                      {Math.round(item.confidence_score * 100)}%
                    </span>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
