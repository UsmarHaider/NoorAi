'use client';

import { QueryAnalysis, ConfidenceScore } from '@/lib/api';
import ConfidenceDisplay from './ConfidenceDisplay';

interface AnalysisPanelProps {
  analysis: QueryAnalysis | null;
  quality: string;
  sourcesCount: number;
  resultsCount?: { quran: number; hadith: number; tafseer: number } | null;
  confidence?: ConfidenceScore | null;
}

const IconBarChart = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <line x1="18" y1="20" x2="18" y2="10" /><line x1="12" y1="20" x2="12" y2="4" /><line x1="6" y1="20" x2="6" y2="14" />
  </svg>
);
const IconSearch = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="11" cy="11" r="8" /><line x1="21" y1="21" x2="16.65" y2="16.65" />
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
const IconStar = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M12 2L15.09 8.26L22 9.27L17 14.14L18.18 21.02L12 17.77L5.82 21.02L7 14.14L2 9.27L8.91 8.26L12 2Z" />
  </svg>
);
const IconCheck = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <polyline points="20 6 9 17 4 12" />
  </svg>
);
const IconMinus = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <line x1="5" y1="12" x2="19" y2="12" />
  </svg>
);
const IconAlert = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <circle cx="12" cy="12" r="10" /><line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" />
  </svg>
);

export default function AnalysisPanel({ analysis, quality, sourcesCount, resultsCount, confidence }: AnalysisPanelProps) {
  if (!analysis && !resultsCount) {
    return (
      <div className="panel">
        <div className="panel-header">
          {IconBarChart}
          <h3>Research Summary</h3>
        </div>
        <div className="panel-content">
          <div className="empty-state">
            <div className="empty-state-icon">{IconSearch}</div>
            <p>Research summary will appear here</p>
          </div>
        </div>
      </div>
    );
  }

  const getQualityLabel = (q: string) => {
    switch (q) {
      case 'excellent': return { label: 'Excellent', icon: IconStar, class: 'excellent' };
      case 'good': return { label: 'Good', icon: IconCheck, class: 'good' };
      case 'adequate': return { label: 'Adequate', icon: IconMinus, class: 'medium' };
      case 'medium': return { label: 'Medium', icon: IconMinus, class: 'medium' };
      case 'needs_improvement': return { label: 'Limited', icon: IconAlert, class: 'poor' };
      case 'poor': return { label: 'Limited', icon: IconAlert, class: 'poor' };
      case 'limited': return { label: 'Limited', icon: IconAlert, class: 'poor' };
      default: return { label: q || 'Unknown', icon: IconMinus, class: '' };
    }
  };

  const qualityInfo = getQualityLabel(quality);

  return (
    <div className="panel">
      <div className="panel-header">
        {IconBarChart}
        <h3>Research Summary</h3>
      </div>
      <div className="panel-content">
        {resultsCount && (
          <div className="results-breakdown">
            <div className="result-item quran">
              <span className="result-icon">{IconBook}</span>
              <span className="result-label">Quran</span>
              <span className="result-count">{resultsCount.quran}</span>
            </div>
            <div className="result-item hadith">
              <span className="result-icon">{IconScroll}</span>
              <span className="result-label">Hadith</span>
              <span className="result-count">{resultsCount.hadith}</span>
            </div>
            <div className="result-item tafseer">
              <span className="result-icon">{IconLibrary}</span>
              <span className="result-label">Tafseer</span>
              <span className="result-count">{resultsCount.tafseer}</span>
            </div>
          </div>
        )}

        {quality && (
          <div className="analysis-item">
            <div className="analysis-label">Research Quality</div>
            <span className={`quality-badge ${qualityInfo.class}`}>
              {qualityInfo.icon} {qualityInfo.label}
            </span>
          </div>
        )}

        {sourcesCount > 0 && (
          <div className="analysis-item">
            <div className="analysis-label">Total Sources Used</div>
            <div className="analysis-value">{sourcesCount} references</div>
          </div>
        )}

        {confidence && (
          <div className="analysis-item confidence-section">
            <ConfidenceDisplay confidence={confidence} />
          </div>
        )}

        {analysis && (
          <>
            {analysis.intent && (
              <div className="analysis-item">
                <div className="analysis-label">Intent</div>
                <div className="analysis-value">{analysis.intent}</div>
              </div>
            )}

            {analysis.topic && (
              <div className="analysis-item">
                <div className="analysis-label">Topic</div>
                <div className="analysis-value" style={{ textTransform: 'capitalize' }}>
                  {analysis.topic}
                </div>
              </div>
            )}

            {analysis.keywords.urdu && analysis.keywords.urdu.length > 0 && (
              <div className="analysis-item">
                <div className="analysis-label">Urdu Keywords</div>
                <div className="keyword-tags">
                  {analysis.keywords.urdu.slice(0, 5).map((kw, i) => (
                    <span key={i} className="keyword-tag urdu">{kw}</span>
                  ))}
                </div>
              </div>
            )}

            {analysis.keywords.arabic && analysis.keywords.arabic.length > 0 && (
              <div className="analysis-item">
                <div className="analysis-label">Arabic Keywords</div>
                <div className="keyword-tags">
                  {analysis.keywords.arabic.slice(0, 5).map((kw, i) => (
                    <span key={i} className="keyword-tag arabic">{kw}</span>
                  ))}
                </div>
              </div>
            )}

            {analysis.keywords.english && analysis.keywords.english.length > 0 && (
              <div className="analysis-item">
                <div className="analysis-label">English Keywords</div>
                <div className="keyword-tags">
                  {analysis.keywords.english.slice(0, 5).map((kw, i) => (
                    <span key={i} className="keyword-tag">{kw}</span>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}
