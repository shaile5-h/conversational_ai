/**
 * NexusBot API Client Module
 * Provides asynchronous wrapper methods for all FastAPI backend endpoints.
 */

const API_BASE_URL = window.location.origin;

class NexusAPIClient {
  constructor(baseUrl = API_BASE_URL) {
    this.baseUrl = baseUrl;
  }

  async _request(endpoint, options = {}) {
    const url = `${this.baseUrl}${endpoint}`;
    const defaultHeaders = {
      'Content-Type': 'application/json',
      'Accept': 'application/json'
    };

    const config = {
      ...options,
      headers: {
        ...defaultHeaders,
        ...options.headers
      }
    };

    try {
      const response = await fetch(url, config);
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.detail || `HTTP Error ${response.status}`);
      }
      return data;
    } catch (error) {
      console.error(`[API Error] ${endpoint}:`, error);
      throw error;
    }
  }

  // 1. Chat Endpoint
  async sendChatMessage(message, sessionId, customerId = 'CUST-1001') {
    return this._request('/api/chat', {
      method: 'POST',
      body: JSON.stringify({
        message,
        session_id: sessionId,
        customer_id: customerId
      })
    });
  }

  // 2. Session Endpoints
  async createNewSession(customerId = 'CUST-1001') {
    return this._request('/api/session', {
      method: 'POST',
      body: JSON.stringify({ customer_id: customerId })
    });
  }

  async getSessionHistory(sessionId) {
    return this._request(`/api/session/${sessionId}`, { method: 'GET' });
  }

  async closeSession(sessionId) {
    return this._request(`/api/session/${sessionId}`, { method: 'DELETE' });
  }

  // 3. Feedback Endpoints
  async submitFeedback({ sessionId, messageId, rating, comment = null, dislikedCategory = null }) {
    return this._request('/api/feedback', {
      method: 'POST',
      body: JSON.stringify({
        session_id: sessionId,
        message_id: messageId,
        rating: rating,
        comment: comment,
        disliked_category: dislikedCategory
      })
    });
  }

  async getDislikedFeedback(limit = 20) {
    return this._request(`/api/feedback/disliked?limit=${limit}`, { method: 'GET' });
  }

  async exportFeedbackDataset() {
    return this._request('/api/feedback/export', { method: 'GET' });
  }

  // 4. Order Endpoints
  async getOrder(orderId) {
    return this._request(`/api/orders/${orderId}`, { method: 'GET' });
  }

  async cancelOrder(orderId, reason = 'Customer requested cancel') {
    return this._request(`/api/orders/${orderId}/cancel`, {
      method: 'POST',
      body: JSON.stringify({ reason })
    });
  }

  async getCustomerOrders(customerId) {
    return this._request(`/api/orders/customer/${customerId}`, { method: 'GET' });
  }

  // 5. Customer Profile Endpoints
  async getCustomerProfile(customerId) {
    return this._request(`/api/customers/${customerId}`, { method: 'GET' });
  }

  async getAllCustomers() {
    return this._request('/api/customers', { method: 'GET' });
  }

  // 6. Analytics & Health Endpoints
  async getAnalyticsMetrics() {
    return this._request('/api/analytics/metrics', { method: 'GET' });
  }

  async getEscalations() {
    return this._request('/api/analytics/escalations', { method: 'GET' });
  }

  async getHealth() {
    return this._request('/api/health', { method: 'GET' });
  }
}

// Export singleton instance
const api = new NexusAPIClient();
