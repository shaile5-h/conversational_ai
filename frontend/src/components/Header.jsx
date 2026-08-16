import React from 'react';
import { Bot, BarChart3, RotateCcw, BookOpen } from 'lucide-react';

export default function Header({
  customers,
  activeCustomerId,
  onCustomerChange,
  onNewSession,
  onOpenAnalytics,
}) {
  return (
    <header className="app-header">
      <div className="brand-section">
        <div className="brand-logo">
          <Bot size={24} />
        </div>
        <div className="brand-title">
          <h1>NexusBot</h1>
          <div className="brand-badge">
            <span className="status-dot"></span>
            <span>Gemini 2.5 Flash Grounded</span>
          </div>
        </div>
      </div>

      <div className="header-actions">
        {/* Customer Profile Switcher */}
        <div className="customer-picker">
          <label htmlFor="customerSelect">User:</label>
          <select
            id="customerSelect"
            className="customer-select"
            value={activeCustomerId}
            onChange={(e) => onCustomerChange(e.target.value)}
          >
            {customers.map((c) => (
              <option key={c.customer_id} value={c.customer_id}>
                {c.full_name} ({c.loyalty_tier})
              </option>
            ))}
            <option value="GUEST">Guest User</option>
          </select>
        </div>

        <button
          className="btn btn-secondary"
          onClick={onOpenAnalytics}
          title="View Telemetry Metrics"
        >
          <BarChart3 size={16} />
          <span>Analytics</span>
        </button>

        <button
          className="btn btn-secondary"
          onClick={onNewSession}
          title="Start fresh conversation"
        >
          <RotateCcw size={16} />
          <span>New Chat</span>
        </button>

        <a
          href="/docs"
          target="_blank"
          rel="noreferrer"
          className="btn btn-secondary"
          title="Open Swagger API documentation"
        >
          <BookOpen size={16} />
          <span>API Docs</span>
        </a>
      </div>
    </header>
  );
}
