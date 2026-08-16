import React, { useState } from 'react';
import { Package, Truck, Check, XCircle } from 'lucide-react';
import { api } from '../services/api';

export default function OrderCard({ order, onCancelled }) {
  const [cancelling, setCancelling] = useState(false);
  const [errorMsg, setErrorMsg] = useState(null);

  if (!order) return null;

  const status = order.status || 'Processing';
  const steps = ['Placed', 'Processing', 'In Transit', 'Delivered'];
  const statusIdx = steps.indexOf(status);

  const handleCancelOrder = async () => {
    if (!window.confirm(`Are you sure you want to cancel order #${order.order_id}?`)) {
      return;
    }
    setCancelling(true);
    setErrorMsg(null);
    try {
      const res = await api.cancelOrder(order.order_id);
      if (onCancelled) onCancelled(res);
    } catch (err) {
      setErrorMsg(err.message);
    } finally {
      setCancelling(false);
    }
  };

  const isCancellable = status === 'Processing' || status === 'Order Placed';

  return (
    <div className="order-tracking-card">
      <div className="order-card-header">
        <span className="order-card-id">
          <Package size={16} style={{ display: 'inline', marginRight: 6 }} />
          Order #{order.order_id}
        </span>
        <span
          className={`order-status-pill status-${status
            .toLowerCase()
            .replace(/\s+/g, '-')}`}
        >
          {status}
        </span>
      </div>

      {/* Progress Stepper */}
      <div className="tracking-stepper">
        {steps.map((st, idx) => {
          let nodeClass = '';
          if (idx < statusIdx) nodeClass = 'completed';
          else if (idx === statusIdx) nodeClass = 'active';

          return (
            <div key={st} className={`step-node ${nodeClass}`}>
              <div className="step-dot">
                {idx < statusIdx ? <Check size={12} /> : idx + 1}
              </div>
              <span className="step-label">{st}</span>
            </div>
          );
        })}
      </div>

      {/* Order Details Grid */}
      <div
        style={{
          fontSize: '0.82rem',
          color: 'var(--text-secondary)',
          display: 'grid',
          gridTemplateColumns: '1fr 1fr',
          gap: '8px',
        }}
      >
        <div>
          <strong>Carrier:</strong> {order.tracking_carrier || 'USPS'}
        </div>
        <div>
          <strong>Tracking #:</strong> {order.tracking_number || 'N/A'}
        </div>
        <div>
          <strong>Estimated ETA:</strong>{' '}
          {order.estimated_delivery || '2-3 Business Days'}
        </div>
        <div>
          <strong>Total:</strong> $
          {order.total_amount ? order.total_amount.toFixed(2) : '0.00'}
        </div>
      </div>

      {/* Items list */}
      {order.items && order.items.length > 0 && (
        <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)' }}>
          <strong>Items:</strong>{' '}
          {order.items.map((i) => `${i.name} (x${i.quantity})`).join(', ')}
        </div>
      )}

      {/* Cancellation Action if eligible */}
      {isCancellable && (
        <div style={{ marginTop: 4, display: 'flex', alignItems: 'center', gap: 10 }}>
          <button
            className="btn btn-secondary"
            style={{ fontSize: '0.75rem', padding: '4px 10px', color: 'var(--rose)' }}
            onClick={handleCancelOrder}
            disabled={cancelling}
          >
            <XCircle size={14} />
            <span>{cancelling ? 'Cancelling...' : 'Cancel Order'}</span>
          </button>
          {errorMsg && (
            <span style={{ fontSize: '0.75rem', color: 'var(--rose)' }}>
              {errorMsg}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
