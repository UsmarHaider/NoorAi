'use client';

import { useState, useEffect } from 'react';
import { Bookmark, getBookmarks, deleteBookmark } from '@/lib/api';

interface BookmarksPanelProps {
  onSelectBookmark?: (bookmark: Bookmark) => void;
  refreshTrigger?: number;
}

const IconBookmark = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M19 21l-7-5-7 5V5a2 2 0 012-2h10a2 2 0 012 2z" />
  </svg>
);
const IconX = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <line x1="18" y1="6" x2="6" y2="18" /><line x1="6" y1="6" x2="18" y2="18" />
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
const IconLibrary = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M2 3h6a4 4 0 014 4v14a3 3 0 00-3-3H2z" /><path d="M22 3h-6a4 4 0 00-4 4v14a3 3 0 013-3h7z" />
  </svg>
);

export default function BookmarksPanel({ onSelectBookmark, refreshTrigger }: BookmarksPanelProps) {
  const [bookmarks, setBookmarks] = useState<Bookmark[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<number | null>(null);

  const fetchBookmarks = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await getBookmarks();
      setBookmarks(data);
    } catch (err) {
      setError('Failed to load bookmarks');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchBookmarks();
  }, [refreshTrigger]);

  const handleDelete = async (e: React.MouseEvent, id: number) => {
    e.stopPropagation();
    if (!confirm('Delete this bookmark?')) return;
    try {
      await deleteBookmark(id);
      setBookmarks(prev => prev.filter(b => b.id !== id));
    } catch (err) {
      console.error('Failed to delete bookmark:', err);
    }
  };

  const formatDate = (dateStr: string) => {
    const date = new Date(dateStr);
    return date.toLocaleDateString('en-US', {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const getSourceIcon = (type: string) => {
    switch (type) {
      case 'quran': return IconBook;
      case 'hadith': return IconScroll;
      case 'tafseer': return IconLibrary;
      default: return IconBook;
    }
  };

  if (loading) {
    return (
      <div className="bookmarks-panel">
        <div className="panel-header">
          <h3>{IconBookmark} Bookmarks</h3>
        </div>
        <div className="panel-content">
          <div className="loading-state">
            <div className="loading-spinner"></div>
            <span>Loading bookmarks...</span>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="bookmarks-panel">
      <div className="panel-header">
        <h3>{IconBookmark} Bookmarks</h3>
        <span className="bookmark-count">{bookmarks.length}</span>
      </div>
      <div className="panel-content">
        {error && (
          <div className="error-message">
            {error}
            <button onClick={fetchBookmarks} className="retry-btn">Retry</button>
          </div>
        )}

        {bookmarks.length === 0 ? (
          <div className="empty-state">
            <div className="empty-icon">{IconBookmark}</div>
            <p>No bookmarks yet</p>
            <span className="empty-hint">Click the bookmark icon on any answer to save it</span>
          </div>
        ) : (
          <div className="bookmarks-list">
            {bookmarks.map((bookmark) => (
              <div
                key={bookmark.id}
                className={`bookmark-item ${expandedId === bookmark.id ? 'expanded' : ''}`}
                onClick={() => setExpandedId(expandedId === bookmark.id ? null : bookmark.id)}
              >
                <div className="bookmark-header">
                  <div className="bookmark-query">{bookmark.query}</div>
                  <div className="bookmark-actions">
                    {bookmark.confidence_score && (
                      <span className="bookmark-confidence">
                        {Math.round(bookmark.confidence_score * 100)}%
                      </span>
                    )}
                    <button
                      className="bookmark-delete"
                      onClick={(e) => handleDelete(e, bookmark.id)}
                      title="Delete bookmark"
                    >
                      {IconX}
                    </button>
                  </div>
                </div>

                {bookmark.topic && (
                  <div className="bookmark-topic">
                    <span className="topic-label">Topic:</span> {bookmark.topic}
                  </div>
                )}

                <div className="bookmark-meta">
                  <span className="bookmark-date">{formatDate(bookmark.created_at)}</span>
                  <span className="bookmark-sources">
                    {bookmark.sources.slice(0, 3).map((s, i) => (
                      <span key={i} className={`source-mini ${s.type}`}>
                        {getSourceIcon(s.type)}
                      </span>
                    ))}
                    {bookmark.sources.length > 3 && (
                      <span className="source-more">+{bookmark.sources.length - 3}</span>
                    )}
                  </span>
                </div>

                {expandedId === bookmark.id && (
                  <div className="bookmark-expanded">
                    <div className="bookmark-answer">
                      {bookmark.answer.slice(0, 300)}
                      {bookmark.answer.length > 300 && '...'}
                    </div>
                    {bookmark.tags.length > 0 && (
                      <div className="bookmark-tags">
                        {bookmark.tags.map((tag, i) => (
                          <span key={i} className="tag">{tag}</span>
                        ))}
                      </div>
                    )}
                    {onSelectBookmark && (
                      <button
                        className="use-bookmark-btn"
                        onClick={(e) => {
                          e.stopPropagation();
                          onSelectBookmark(bookmark);
                        }}
                      >
                        Use this answer
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
