/**
 * NexusBot Conversational AI - Main Application Controller
 */

// Application State
const state = {
  sessionId: null,
  customerId: 'CUST-1001',
  customerProfile: null,
  isWaiting: false,
  pendingFeedback: null
};

// DOM Elements
const elements = {
  chatMessages: document.getElementById('chatMessages'),
  chatForm: document.getElementById('chatForm'),
  chatInput: document.getElementById('chatInput'),
  sendBtn: document.getElementById('sendBtn'),
  suggestedActions: document.getElementById('suggestedActions'),
  typingIndicator: document.getElementById('typingIndicator'),
  escalationBanner: document.getElementById('escalationBanner'),
  escalationTicketText: document.getElementById('escalationTicketText'),
  customerSelect: document.getElementById('customerSelect'),
  profileName: document.getElementById('profileName'),
  loyaltyBadge: document.getElementById('loyaltyBadge'),
  profileEmail: document.getElementById('profileEmail'),
  profileAddress: document.getElementById('profileAddress'),
  ordersList: document.getElementById('ordersList'),
  newSessionBtn: document.getElementById('newSessionBtn'),
  analyticsBtn: document.getElementById('analyticsBtn'),
  feedbackModal: document.getElementById('feedbackModal'),
  feedbackForm: document.getElementById('feedbackForm'),
  closeFeedbackBtn: document.getElementById('closeFeedbackBtn'),
  analyticsModal: document.getElementById('analyticsModal'),
  closeAnalyticsBtn: document.getElementById('closeAnalyticsBtn'),
  analyticsContent: document.getElementById('analyticsContent')
};

// Simple Lightweight Markdown Formatter
function formatMarkdown(text) {
  if (!text) return '';
  let html = text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');

  // Code snippets
  html = html.replace(/`([^`]+)`/g, '<code>$1</code>');
  // Bold
  html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');
  
  // Lists
  const lines = html.split('\n');
  let inList = false;
  let result = [];

  for (let line of lines) {
    if (line.trim().startsWith('- ') || line.trim().startsWith('* ')) {
      if (!inList) {
        result.push('<ul>');
        inList = true;
      }
      result.push(`<li>${line.trim().substring(2)}</li>`);
    } else {
      if (inList) {
        result.push('</ul>');
        inList = false;
      }
      if (line.trim()) {
        result.push(`<p>${line}</p>`);
      }
    }
  }
  if (inList) result.push('</ul>');

  return result.join('');
}

// Initialize Application
async function initApp() {
  bindEvents();
  await loadCustomers();
  await switchCustomer(state.customerId);
}

// Bind DOM Event Listeners
function bindEvents() {
  elements.chatForm.addEventListener('submit', handleMessageSubmit);
  
  elements.chatInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      elements.chatForm.dispatchEvent(new Event('submit'));
    }
  });

  elements.customerSelect.addEventListener('change', (e) => {
    switchCustomer(e.target.value);
  });

  elements.newSessionBtn.addEventListener('click', startNewSession);
  elements.analyticsBtn.addEventListener('click', openAnalyticsModal);
  
  elements.closeFeedbackBtn.addEventListener('click', () => {
    elements.feedbackModal.classList.remove('active');
  });

  elements.closeAnalyticsBtn.addEventListener('click', () => {
    elements.analyticsModal.classList.remove('active');
  });

  elements.feedbackForm.addEventListener('submit', handleFeedbackSubmit);
}

// Load Customer List for Switcher
async function loadCustomers() {
  try {
    const customers = await api.getAllCustomers();
    elements.customerSelect.innerHTML = '';
    
    customers.forEach(c => {
      const opt = document.createElement('option');
      opt.value = c.customer_id;
      opt.textContent = `${c.full_name} (${c.loyalty_tier})`;
      elements.customerSelect.appendChild(opt);
    });

    const guestOpt = document.createElement('option');
    guestOpt.value = 'GUEST';
    guestOpt.textContent = 'Guest User';
    elements.customerSelect.appendChild(guestOpt);
  } catch (err) {
    console.error('Failed to load customers:', err);
  }
}

// Switch Active Customer Profile
async function switchCustomer(customerId) {
  state.customerId = customerId;
  elements.customerSelect.value = customerId;

  if (customerId === 'GUEST') {
    state.customerProfile = {
      full_name: 'Guest Shopper',
      email: 'guest@example.com',
      loyalty_tier: 'Bronze',
      shipping_address: 'N/A',
      orders: []
    };
  } else {
    try {
      state.customerProfile = await api.getCustomerProfile(customerId);
    } catch (err) {
      console.error('Failed to fetch profile:', err);
    }
  }

  updateSidebarProfile();
  await startNewSession();
}

// Update Left Sidebar with Customer Data & Recent Orders
function updateSidebarProfile() {
  if (!state.customerProfile) return;
  const p = state.customerProfile;

  elements.profileName.textContent = p.full_name;
  elements.profileEmail.textContent = p.email;
  elements.profileAddress.textContent = p.shipping_address || 'No address on file';
  
  const tier = (p.loyalty_tier || 'Bronze').toLowerCase();
  elements.loyaltyBadge.className = `tier-badge tier-${tier}`;
  elements.loyaltyBadge.textContent = p.loyalty_tier || 'Bronze';

  // Render recent orders
  elements.ordersList.innerHTML = '';
  const orders = p.orders || [];

  if (orders.length === 0) {
    elements.ordersList.innerHTML = '<div style="font-size:0.8rem; color:var(--text-muted);">No recent orders found.</div>';
    return;
  }

  orders.slice(0, 4).forEach(ord => {
    const card = document.createElement('div');
    card.className = 'order-mini-card';
    const statusClass = `status-${ord.status.toLowerCase().replace(/\s+/g, '-')}`;
    
    card.innerHTML = `
      <div class="order-mini-header">
        <span class="order-mini-id">${ord.order_id}</span>
        <span class="order-status-pill ${statusClass}">${ord.status}</span>
      </div>
      <div class="order-mini-summary">${ord.items ? ord.items.length : 1} item(s) • $${ord.total_amount ? ord.total_amount.toFixed(2) : '0.00'}</div>
    `;

    card.addEventListener('click', () => {
      elements.chatInput.value = `Where is my order #${ord.order_id}?`;
      elements.chatForm.dispatchEvent(new Event('submit'));
    });

    elements.ordersList.appendChild(card);
  });
}

// Start New Conversational Session
async function startNewSession() {
  elements.chatMessages.innerHTML = '';
  elements.escalationBanner.classList.remove('active');
  setWaiting(true);

  try {
    const sessionData = await api.createNewSession(state.customerId);
    state.sessionId = sessionData.session_id;

    // Render Onboarding Greeting
    renderAssistantMessage({
      message_id: sessionData.greeting_message_id,
      reply: sessionData.greeting,
      intent: 'GREETING_ONBOARDING',
      suggested_actions: sessionData.suggested_actions || []
    });
  } catch (err) {
    console.error('Failed to create session:', err);
  } finally {
    setWaiting(false);
  }
}

// Handle Message Submit
async function handleMessageSubmit(e) {
  e.preventDefault();
  const text = elements.chatInput.value.trim();
  if (!text || state.isWaiting) return;

  elements.chatInput.value = '';
  renderUserMessage(text);
  setWaiting(true);

  try {
    const response = await api.sendChatMessage(text, state.sessionId, state.customerId);
    renderAssistantMessage(response);
  } catch (err) {
    renderAssistantMessage({
      message_id: 0,
      reply: `⚠️ Error communicating with server: ${err.message}`,
      intent: 'ERROR',
      suggested_actions: ['Try again', 'Talk to a human']
    });
  } finally {
    setWaiting(false);
  }
}

// Set Waiting / Typing State
function setWaiting(waiting) {
  state.isWaiting = waiting;
  elements.sendBtn.disabled = waiting;
  if (waiting) {
    elements.typingIndicator.classList.add('active');
    elements.chatMessages.appendChild(elements.typingIndicator);
    elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
  } else {
    elements.typingIndicator.classList.remove('active');
  }
}

// Render User Message Bubble
function renderUserMessage(text) {
  const row = document.createElement('div');
  row.className = 'message-row user';
  row.innerHTML = `
    <div class="message-avatar">👤</div>
    <div class="message-content-wrapper">
      <div class="message-bubble">${formatMarkdown(text)}</div>
    </div>
  `;
  elements.chatMessages.appendChild(row);
  elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
}

// Render Assistant Message Bubble with Rich Cards & Citations
function renderAssistantMessage(data) {
  const row = document.createElement('div');
  row.className = 'message-row assistant';

  let orderCardHtml = '';
  if (data.order_details) {
    orderCardHtml = buildOrderTrackingCard(data.order_details);
  }

  let sourcesHtml = '';
  if (data.retrieved_sources && data.retrieved_sources.length > 0) {
    sourcesHtml = buildSourcesAccordion(data.retrieved_sources);
  }

  // Handle Escalation Banner
  if (data.is_escalated && data.escalation_ticket_id) {
    elements.escalationTicketText.textContent = `Escalation Ticket: ${data.escalation_ticket_id} (Assigned to Live Agent Queue)`;
    elements.escalationBanner.classList.add('active');
  }

  row.innerHTML = `
    <div class="message-avatar">🤖</div>
    <div class="message-content-wrapper">
      <div class="message-bubble">
        ${formatMarkdown(data.reply)}
        ${orderCardHtml}
        ${sourcesHtml}
      </div>
      <div class="message-meta-bar">
        <span class="meta-tag">⚡ ${data.intent || 'FAQ'}</span>
        ${data.response_time_ms ? `<span class="meta-tag">⏱️ ${data.response_time_ms}ms</span>` : ''}
        ${data.message_id ? `
          <div class="meta-feedback-actions">
            <button class="feedback-btn" title="Helpful answer" onclick="onFeedbackClick(${data.message_id}, 1, this)">👍</button>
            <button class="feedback-btn" title="Not helpful" onclick="onFeedbackClick(${data.message_id}, -1, this)">👎</button>
          </div>
        ` : ''}
      </div>
    </div>
  `;

  elements.chatMessages.appendChild(row);
  elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;

  // Render suggested quick actions
  renderSuggestedActions(data.suggested_actions || []);
}

// Build Interactive Order Tracking Card
function buildOrderTrackingCard(order) {
  const status = order.status || 'Processing';
  const steps = ['Placed', 'Processing', 'In Transit', 'Delivered'];
  const statusIdx = steps.indexOf(status);

  let stepperHtml = '';
  steps.forEach((st, idx) => {
    let nodeClass = '';
    if (idx < statusIdx) nodeClass = 'completed';
    else if (idx === statusIdx) nodeClass = 'active';
    
    stepperHtml += `
      <div class="step-node ${nodeClass}">
        <div class="step-dot">${idx < statusIdx ? '✓' : idx + 1}</div>
        <span class="step-label">${st}</span>
      </div>
    `;
  });

  return `
    <div class="order-tracking-card">
      <div class="order-card-header">
        <span class="order-card-id">📦 Order #${order.order_id}</span>
        <span class="order-status-pill status-${status.toLowerCase().replace(/\s+/g, '-')}">${status}</span>
      </div>
      <div class="tracking-stepper">
        ${stepperHtml}
      </div>
      <div style="font-size: 0.82rem; color: var(--text-secondary); display: grid; grid-template-columns: 1fr 1fr; gap: 6px;">
        <div><strong>Carrier:</strong> ${order.tracking_carrier || 'USPS'}</div>
        <div><strong>Tracking #:</strong> ${order.tracking_number || 'N/A'}</div>
        <div><strong>Estimated ETA:</strong> ${order.estimated_delivery || '2-3 Business Days'}</div>
        <div><strong>Total:</strong> $${order.total_amount ? order.total_amount.toFixed(2) : '0.00'}</div>
      </div>
    </div>
  `;
}

// Build Collapsible Sources & Policy Grounding Accordion
function buildSourcesAccordion(sources) {
  const id = `sources-${Date.now()}`;
  let itemsHtml = '';
  
  sources.forEach(s => {
    const pct = Math.round(s.confidence_score * 100);
    itemsHtml += `
      <div class="source-item">
        <div class="source-title">
          <span class="source-id-badge">${s.id}</span>
          <span>${s.question}</span>
        </div>
        <div class="confidence-meter">${pct}% Match</div>
      </div>
    `;
  });

  return `
    <div class="sources-container">
      <button class="sources-toggle" onclick="toggleSources('${id}', this)">
        📚 Verified Policy Sources (${sources.length}) ▾
      </button>
      <div class="sources-list" id="${id}">
        ${itemsHtml}
      </div>
    </div>
  `;
}

// Toggle Sources Dropdown
window.toggleSources = function(id, btn) {
  const el = document.getElementById(id);
  if (el) {
    el.classList.toggle('open');
    btn.textContent = el.classList.contains('open') 
      ? `📚 Hide Policy Sources ▴`
      : `📚 Verified Policy Sources ▾`;
  }
};

// Render Suggested Quick Action Chips
function renderSuggestedActions(actions) {
  elements.suggestedActions.innerHTML = '';
  if (!actions || actions.length === 0) return;

  actions.forEach(act => {
    const chip = document.createElement('button');
    chip.className = 'action-chip';
    chip.textContent = act;
    chip.addEventListener('click', () => {
      elements.chatInput.value = act;
      elements.chatForm.dispatchEvent(new Event('submit'));
    });
    elements.suggestedActions.appendChild(chip);
  });
}

// Feedback Click Handler
window.onFeedbackClick = async function(messageId, rating, btn) {
  if (rating === 1) {
    // Thumbs up: submit directly
    try {
      await api.submitFeedback({
        sessionId: state.sessionId,
        messageId: messageId,
        rating: 1
      });
      btn.classList.add('active-positive');
      btn.disabled = true;
    } catch (err) {
      console.error('Failed to submit feedback:', err);
    }
  } else {
    // Thumbs down: open modal for comment / category
    state.pendingFeedback = { messageId, btn };
    elements.feedbackModal.classList.add('active');
  }
};

// Handle Feedback Modal Form Submit
async function handleFeedbackSubmit(e) {
  e.preventDefault();
  if (!state.pendingFeedback) return;

  const category = document.getElementById('feedbackCategory').value;
  const comment = document.getElementById('feedbackComment').value.trim();

  try {
    await api.submitFeedback({
      sessionId: state.sessionId,
      messageId: state.pendingFeedback.messageId,
      rating: -1,
      comment: comment || null,
      dislikedCategory: category || 'General Unhelpful'
    });

    state.pendingFeedback.btn.classList.add('active-negative');
    state.pendingFeedback.btn.disabled = true;
    elements.feedbackModal.classList.remove('active');
    document.getElementById('feedbackComment').value = '';
  } catch (err) {
    alert('Failed to submit review: ' + err.message);
  }
}

// Open Telemetry & Analytics Dashboard Modal
async function openAnalyticsModal() {
  elements.analyticsModal.classList.add('active');
  elements.analyticsContent.innerHTML = '<div style="color:var(--text-muted); padding:20px; text-align:center;">Loading analytics metrics...</div>';

  try {
    const metrics = await api.getAnalyticsMetrics();
    elements.analyticsContent.innerHTML = `
      <div class="analytics-grid">
        <div class="stat-card">
          <div class="stat-label">Total Sessions</div>
          <div class="stat-value blue">${metrics.total_sessions}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Total Messages</div>
          <div class="stat-value blue">${metrics.total_messages}</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Escalation Rate</div>
          <div class="stat-value amber">${metrics.escalation_rate_pct}%</div>
        </div>
        <div class="stat-card">
          <div class="stat-label">Positive Feedback</div>
          <div class="stat-value green">${metrics.positive_feedback_pct}%</div>
        </div>
      </div>
      <div style="font-size:0.85rem; color:var(--text-secondary); margin-top:10px;">
        <strong>Total Escalations:</strong> ${metrics.total_escalations} | 
        <strong>Avg Sentiment Polarity:</strong> ${metrics.average_sentiment}
      </div>
    `;
  } catch (err) {
    elements.analyticsContent.innerHTML = `<div style="color:var(--rose);">Error loading metrics: ${err.message}</div>`;
  }
}

// Boot application when DOM is ready
document.addEventListener('DOMContentLoaded', initApp);
