import React, { useState } from 'react';
import { BookOpen, ChevronDown, ChevronUp } from 'lucide-react';

export default function SourcesAccordion({ sources }) {
  const [isOpen, setIsOpen] = useState(false);

  if (!sources || sources.length === 0) return null;

  return (
    <div className="sources-container">
      <button
        className="sources-toggle"
        onClick={() => setIsOpen(!isOpen)}
        title="View retrieved policy grounding documents"
      >
        <BookOpen size={14} />
        <span>
          {isOpen ? 'Hide Policy Sources' : `Verified Policy Sources (${sources.length})`}
        </span>
        {isOpen ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
      </button>

      {isOpen && (
        <div className="sources-list">
          {sources.map((s, idx) => {
            const pct = Math.round((s.confidence_score || 0) * 100);
            return (
              <div key={s.id || idx} className="source-item">
                <div className="source-title">
                  <span className="source-id-badge">{s.id}</span>
                  <span>{s.question}</span>
                </div>
                <div className="confidence-meter">{pct}% Match</div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
