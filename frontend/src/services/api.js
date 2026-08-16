/**
 * NexusBot API Service for React Application
 */

const API_BASE = ''; // Proxied via Vite /api

async function request(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`;
  const defaultHeaders = {
    'Content-Type': 'application/json',
    'Accept': 'application/json',
  };

  const config = {
    ...options,
    headers: {
      ...defaultHeaders,
      ...options.headers,
    },
  };

  try {
    const res = await fetch(url, config);
    const data = await res.json();
    if (!res.ok) {
      throw new Error(data.detail || `HTTP Error ${res.status}`);
    }
    return data;
  } catch (err) {
    console.error(`[API Error] ${endpoint}:`, err);
    throw err;
  }
}

export const api = {
  // Chat
  sendChatMessage: (message, sessionId, customerId = 'CUST-1001') =>
    request('/api/chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        session_id: sessionId,
        customer_id: customerId,
      }),
    }),

  // Session
  createNewSession: (customerId = 'CUST-1001') =>
    request('/api/session', {
      method: 'POST',
      body: JSON.stringify({ customer_id: customerId }),
    }),

  getSessionDetails: (sessionId) => request(`/api/session/${sessionId}`),

  closeSession: (sessionId) =>
    request(`/api/session/${sessionId}`, { method: 'DELETE' }),

  // Feedback
  submitFeedback: ({ sessionId, messageId, rating, comment = null, dislikedCategory = null }) =>
    request('/api/feedback', {
      method: 'POST',
      body: JSON.stringify({
        session_id: sessionId,
        message_id: messageId,
        rating,
        comment,
        disliked_category: dislikedCategory,
      }),
    }),

  getDislikedFeedback: (limit = 50) =>
    request(`/api/feedback/disliked?limit=${limit}`),

  exportFeedback: () => request('/api/feedback/export'),

  // Orders
  getOrder: (orderId) => request(`/api/orders/${orderId}`),

  cancelOrder: (orderId, reason = 'Customer requested cancellation') =>
    request(`/api/orders/${orderId}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),

  getCustomerOrders: (customerId) =>
    request(`/api/orders/customer/${customerId}`),

  // Customers
  getAllCustomers: () => request('/api/customers'),

  getCustomerProfile: (customerId) => request(`/api/customers/${customerId}`),

  // Analytics & Health
  getMetrics: () => request('/api/analytics/metrics'),

  getEscalations: () => request('/api/analytics/escalations'),

  getHealth: () => request('/api/health'),
};
