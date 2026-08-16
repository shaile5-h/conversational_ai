import React from 'react';
import { AlertCircle } from 'lucide-react';

export default function EscalationBanner({ ticketId }) {
  if (!ticketId) return null;

  return (
    <div className="escalation-banner">
      <div className="escalation-info">
        <span className="escalation-badge">ESCALATED</span>
        <span className="escalation-text">
          <AlertCircle size={15} style={{ display: 'inline', marginRight: 6, verticalAlign: 'middle' }} />
          Escalation Ticket: <strong>{ticketId}</strong> (Assigned to Live Agent Queue)
        </span>
      </div>
      <span style={{ fontSize: '0.75rem', color: 'var(--amber)', fontWeight: 600 }}>
        Queue Position #1 • Estimated Wait: &lt; 2 mins
      </span>
    </div>
  );
}
