'use client';

import { ConfidenceScore } from '@/lib/api';

interface ConfidenceDisplayProps {
  confidence: ConfidenceScore;
  compact?: boolean;
}

const IconCheck = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{ width: 10, height: 10 }}>
    <polyline points="20 6 9 17 4 12" />
  </svg>
);
const IconMinus = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{ width: 10, height: 10 }}>
    <line x1="5" y1="12" x2="19" y2="12" />
  </svg>
);
const IconAlert = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" style={{ width: 10, height: 10 }}>
    <line x1="12" y1="8" x2="12" y2="12" /><line x1="12" y1="16" x2="12.01" y2="16" />
  </svg>
);
const IconWarning = (
  <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    <path d="M10.29 3.86L1.82 18a2 2 0 001.71 3h16.94a2 2 0 001.71-3L13.71 3.86a2 2 0 00-3.42 0z" /><line x1="12" y1="9" x2="12" y2="13" /><line x1="12" y1="17" x2="12.01" y2="17" />
  </svg>
);

export default function ConfidenceDisplay({ confidence, compact = false }: ConfidenceDisplayProps) {
  const getTierColor = (tier: string) => {
    switch (tier) {
      case 'high': return '#3d8f58';
      case 'medium': return '#c9a84c';
      case 'low': return '#c4453a';
      default: return '#968b7d';
    }
  };

  const getTierIcon = (tier: string) => {
    switch (tier) {
      case 'high': return IconCheck;
      case 'medium': return IconMinus;
      case 'low': return IconAlert;
      default: return IconMinus;
    }
  };

  const percentage = Math.round(confidence.overall * 100);
  const tierColor = getTierColor(confidence.tier);

  if (compact) {
    return (
      <div className="confidence-compact" title={confidence.explanation}>
        <span
          className="confidence-badge"
          style={{ backgroundColor: tierColor }}
        >
          {getTierIcon(confidence.tier)} {percentage}%
        </span>
      </div>
    );
  }

  return (
    <div className="confidence-display">
      <div className="confidence-header">
        <span className="confidence-label">Confidence</span>
        <span
          className="confidence-tier-badge"
          style={{ backgroundColor: tierColor }}
        >
          {confidence.tier.toUpperCase()}
        </span>
      </div>

      <div className="confidence-meter">
        <div
          className="confidence-fill"
          style={{
            width: `${percentage}%`,
            backgroundColor: tierColor
          }}
        />
        <span className="confidence-percentage">{percentage}%</span>
      </div>

      <div className="confidence-breakdown">
        <div className="breakdown-item" title="Query understanding">
          <span className="breakdown-label">Intent</span>
          <div className="breakdown-bar">
            <div className="breakdown-fill" style={{ width: `${confidence.breakdown.intent * 100}%` }} />
          </div>
        </div>
        <div className="breakdown-item" title="Search result relevance">
          <span className="breakdown-label">Search</span>
          <div className="breakdown-bar">
            <div className="breakdown-fill" style={{ width: `${confidence.breakdown.search * 100}%` }} />
          </div>
        </div>
        <div className="breakdown-item" title="Citation verification">
          <span className="breakdown-label">Citations</span>
          <div className="breakdown-bar">
            <div className="breakdown-fill" style={{ width: `${confidence.breakdown.citation * 100}%` }} />
          </div>
        </div>
        <div className="breakdown-item" title="Source diversity">
          <span className="breakdown-label">Coverage</span>
          <div className="breakdown-bar">
            <div className="breakdown-fill" style={{ width: `${confidence.breakdown.coverage * 100}%` }} />
          </div>
        </div>
        <div className="breakdown-item" title="Source authority">
          <span className="breakdown-label">Authority</span>
          <div className="breakdown-bar">
            <div className="breakdown-fill" style={{ width: `${confidence.breakdown.authority * 100}%` }} />
          </div>
        </div>
      </div>

      {confidence.warnings.length > 0 && (
        <div className="confidence-warnings">
          {confidence.warnings.map((warning, i) => (
            <div key={i} className="warning-item">
              {IconWarning}
              <span>{warning}</span>
            </div>
          ))}
        </div>
      )}

      <div className="confidence-explanation">
        {confidence.explanation}
      </div>
    </div>
  );
}
