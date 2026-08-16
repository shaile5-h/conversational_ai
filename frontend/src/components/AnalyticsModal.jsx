import React, { useEffect, useState } from 'react';
import { X, Download } from 'lucide-react';
import { api } from '../services/api';

export default function AnalyticsModal({ isOpen, onClose }) {
  const [metrics, setMetrics] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [exporting, setExporting] = useState(false);
  const [exportMsg, setExportMsg] = useState(null);

  useEffect(() => {
    if (!isOpen) return;
    setLoading(true);
    setError(null);
    setExportMsg(null);

    api
      .getMetrics()
      .then((data) => {
        setMetrics(data);
        setLoading(false);
      })
      .catch((err) => {
        setError(err.message);
        setLoading(false);
      });
  }, [isOpen]);

  const handleExport = async () => {
    setExporting(true);
    try {
      const res = await api.exportFeedback();
      setExportMsg(`Export saved to: ${res.export_path}`);
    } catch (err) {
      setExportMsg(`Export failed: ${err.message}`);
    } finally {
      setExporting(false);
    }
  };

  if (!isOpen) return null;

  return (
    <div className="modal-overlay">
      <div className="modal-card">
        <div className="modal-header">
          <h2>System Telemetry & Analytics</h2>
          <button className="close-modal-btn" onClick={onClose}>
            <X size={20} />
          </button>
        </div>

        {loading ? (
          <div style={{ color: 'var(--text-muted)', textAlign: 'center', padding: '24px 0' }}>
            Loading telemetry metrics...
          </div>
        ) : error ? (
          <div style={{ color: 'var(--rose)', padding: '16px 0' }}>Error: {error}</div>
        ) : metrics ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {/* KPI Grid */}
            <div className="analytics-grid">
              <div className="stat-card">
                <div className="stat-label">Total Sessions</div>
                <div className="stat-value blue">{metrics.total_sessions}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Total Messages</div>
                <div className="stat-value blue">{metrics.total_messages}</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Escalation Rate</div>
                <div className="stat-value amber">{metrics.escalation_rate_pct}%</div>
              </div>
              <div className="stat-card">
                <div className="stat-label">Positive Feedback</div>
                <div className="stat-value green">{metrics.positive_feedback_pct}%</div>
              </div>
            </div>

            {/* Secondary telemetry */}
            <div
              style={{
                fontSize: '0.85rem',
                color: 'var(--text-secondary)',
                backgroundColor: 'var(--bg-surface-elevated)',
                padding: '12px',
                borderRadius: 'var(--radius-md)',
              }}
            >
              <div>
                <strong>Total Escalation Tickets:</strong> {metrics.total_escalations}
              </div>
              <div>
                <strong>Average Sentiment Polarity:</strong> {metrics.average_sentiment}
              </div>
              <div>
                <strong>Total User Ratings:</strong> {metrics.total_feedbacks} (👍{' '}
                {metrics.positive_feedback_count} | 👎 {metrics.negative_feedback_count})
              </div>
            </div>

            {/* Export Negative Feedback Button */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
              <button
                className="btn btn-secondary"
                style={{ alignSelf: 'flex-start' }}
                onClick={handleExport}
                disabled={exporting}
              >
                <Download size={15} />
                <span>{exporting ? 'Exporting...' : 'Export Negative Feedback (JSON)'}</span>
              </button>
              {exportMsg && (
                <div style={{ fontSize: '0.78rem', color: 'var(--emerald)' }}>{exportMsg}</div>
              )}
            </div>
          </div>
        ) : null}

        <div style={{ display: 'flex', justifyContent: 'flex-end', marginTop: 10 }}>
          <button className="btn btn-secondary" onClick={onClose}>
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
