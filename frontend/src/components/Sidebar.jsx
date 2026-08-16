import React from 'react';
import { User, Package, BookMarked } from 'lucide-react';

export default function Sidebar({ profile, onSelectOrder }) {
  if (!profile) return null;

  const orders = profile.orders || [];
  const tier = (profile.loyalty_tier || 'Bronze').toLowerCase();

  return (
    <aside className="sidebar">
      {/* Customer Account Profile Card */}
      <div className="sidebar-card">
        <h3>
          <span>Customer Account</span>
          <User size={16} />
        </h3>
        <div className="profile-info">
          <div className="profile-name-row">
            <span className="profile-name">{profile.full_name}</span>
            <span className={`tier-badge tier-${tier}`}>
              {profile.loyalty_tier || 'Bronze'}
            </span>
          </div>
          <div className="profile-detail">{profile.email}</div>
          <div className="profile-detail">
            {profile.shipping_address || 'No address on file'}
          </div>
        </div>
      </div>

      {/* Recent Orders Card */}
      <div className="sidebar-card">
        <h3>
          <span>Recent Orders</span>
          <Package size={16} />
        </h3>
        <div className="orders-list">
          {orders.length === 0 ? (
            <div style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}>
              No recent orders found.
            </div>
          ) : (
            orders.slice(0, 4).map((ord) => {
              const statusClass = `status-${ord.status.toLowerCase().replace(/\s+/g, '-')}`;
              return (
                <div
                  key={ord.order_id}
                  className="order-mini-card"
                  onClick={() => onSelectOrder(ord.order_id)}
                  title="Click to track this order in chat"
                >
                  <div className="order-mini-header">
                    <span className="order-mini-id">{ord.order_id}</span>
                    <span className={`order-status-pill ${statusClass}`}>
                      {ord.status}
                    </span>
                  </div>
                  <div className="order-mini-summary">
                    {ord.items ? ord.items.length : 1} item(s) • $
                    {ord.total_amount ? ord.total_amount.toFixed(2) : '0.00'}
                  </div>
                </div>
              );
            })
          )}
        </div>
      </div>

      {/* Knowledge Categories */}
      <div className="sidebar-card">
        <h3>
          <span>Knowledge Categories</span>
          <BookMarked size={16} />
        </h3>
        <div
          style={{
            display: 'flex',
            flexDirection: 'column',
            gap: '8px',
            fontSize: '0.8rem',
            color: 'var(--text-secondary)',
          }}
        >
          <div>📦 Shipping & Deliveries (18 FAQs)</div>
          <div>🔄 Returns & Refunds (18 FAQs)</div>
          <div>💳 Payments & Invoicing (14 FAQs)</div>
          <div>🛡️ Warranties & Care (12 FAQs)</div>
          <div>🔐 Accounts & Security (10 FAQs)</div>
          <div>🤝 Customer Escalation (8 FAQs)</div>
        </div>
      </div>
    </aside>
  );
}
