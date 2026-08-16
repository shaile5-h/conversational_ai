import React, { useState, useEffect } from 'react';
import Header from './components/Header';
import Sidebar from './components/Sidebar';
import ChatArea from './components/ChatArea';
import FeedbackModal from './components/FeedbackModal';
import AnalyticsModal from './components/AnalyticsModal';
import { api } from './services/api';

export default function App() {
  const [customers, setCustomers] = useState([]);
  const [activeCustomerId, setActiveCustomerId] = useState('CUST-1001');
  const [customerProfile, setCustomerProfile] = useState(null);
  
  const [sessionId, setSessionId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [suggestedActions, setSuggestedActions] = useState([]);
  const [escalationTicketId, setEscalationTicketId] = useState(null);
  
  const [inputValue, setInputValue] = useState('');
  const [isWaiting, setIsWaiting] = useState(false);
  const [feedbackState, setFeedbackState] = useState({}); // { messageId: 1 | -1 }
  
  const [isFeedbackModalOpen, setIsFeedbackModalOpen] = useState(false);
  const [feedbackTarget, setFeedbackTarget] = useState(null);
  const [isAnalyticsModalOpen, setIsAnalyticsModalOpen] = useState(false);

  // Load customer list on startup
  useEffect(() => {
    api
      .getAllCustomers()
      .then((data) => setCustomers(data))
      .catch((err) => console.error('Failed to load customers:', err));
  }, []);

  // Load profile and start session when active customer changes
  useEffect(() => {
    if (activeCustomerId === 'GUEST') {
      setCustomerProfile({
        customer_id: 'GUEST',
        full_name: 'Guest Shopper',
        email: 'guest@example.com',
        loyalty_tier: 'Bronze',
        shipping_address: 'No address on file',
        orders: [],
      });
      initNewSession('GUEST');
    } else {
      api
        .getCustomerProfile(activeCustomerId)
        .then((profile) => {
          setCustomerProfile(profile);
          initNewSession(activeCustomerId);
        })
        .catch((err) => console.error('Failed to load profile:', err));
    }
  }, [activeCustomerId]);

  // Start new conversational session
  const initNewSession = async (custId) => {
    setMessages([]);
    setSuggestedActions([]);
    setEscalationTicketId(null);
    setFeedbackState({});
    setIsWaiting(true);

    try {
      const sessionData = await api.createNewSession(custId);
      setSessionId(sessionData.session_id);

      // Add onboarding assistant greeting
      setMessages([
        {
          id: sessionData.greeting_message_id,
          sender: 'assistant',
          content: sessionData.greeting,
          intent: 'GREETING_ONBOARDING',
          timestamp: sessionData.created_at,
        },
      ]);
      setSuggestedActions(sessionData.suggested_actions || []);
    } catch (err) {
      console.error('Failed to initialize session:', err);
    } finally {
      setIsWaiting(false);
    }
  };

  // Send message handler
  const handleSendMessage = async (text) => {
    if (!text || isWaiting) return;
    setInputValue('');

    const userMsg = {
      id: `user-${Date.now()}`,
      sender: 'user',
      content: text,
      timestamp: new Date().toISOString(),
    };

    setMessages((prev) => [...prev, userMsg]);
    setIsWaiting(true);

    try {
      const response = await api.sendChatMessage(text, sessionId, activeCustomerId);

      const assistantMsg = {
        id: response.message_id,
        sender: 'assistant',
        content: response.reply,
        intent: response.intent,
        sentimentScore: response.sentiment_score,
        sentimentLabel: response.sentiment_label,
        responseTimeMs: response.response_time_ms,
        retrievedSources: response.retrieved_sources,
        orderDetails: response.order_details,
        timestamp: new Date().toISOString(),
      };

      setMessages((prev) => [...prev, assistantMsg]);
      setSuggestedActions(response.suggested_actions || []);

      if (response.is_escalated && response.escalation_ticket_id) {
        setEscalationTicketId(response.escalation_ticket_id);
      }
    } catch (err) {
      setMessages((prev) => [
        ...prev,
        {
          id: `error-${Date.now()}`,
          sender: 'assistant',
          content: `⚠️ Error communicating with server: ${err.message}`,
          intent: 'ERROR',
          timestamp: new Date().toISOString(),
        },
      ]);
      setSuggestedActions(['Try again', 'Talk to a human']);
    } finally {
      setIsWaiting(false);
    }
  };

  // Feedback handler
  const handleFeedback = (messageId, rating) => {
    if (rating === 1) {
      // Positive feedback: submit directly
      api
        .submitFeedback({
          sessionId,
          messageId,
          rating: 1,
        })
        .then(() => {
          setFeedbackState((prev) => ({ ...prev, [messageId]: 1 }));
        })
        .catch((err) => console.error('Failed to submit thumbs up:', err));
    } else {
      // Negative feedback: open modal
      setFeedbackTarget({ sessionId, messageId });
      setIsFeedbackModalOpen(true);
    }
  };

  const handleFeedbackModalSuccess = (messageId) => {
    setFeedbackState((prev) => ({ ...prev, [messageId]: -1 }));
  };

  // When order is cancelled from order card
  const handleOrderCancelled = (result) => {
    if (customerProfile) {
      // Refresh profile orders
      api
        .getCustomerProfile(activeCustomerId)
        .then((p) => setCustomerProfile(p))
        .catch(() => {});
    }
    // Append assistant confirmation note
    setMessages((prev) => [
      ...prev,
      {
        id: `sys-${Date.now()}`,
        sender: 'assistant',
        content: `✅ ${result.message || 'Your order has been cancelled and refunded.'}`,
        intent: 'ORDER_TRACKING',
        timestamp: new Date().toISOString(),
      },
    ]);
  };

  return (
    <div className="app-container">
      {/* Top Header */}
      <Header
        customers={customers}
        activeCustomerId={activeCustomerId}
        onCustomerChange={(id) => setActiveCustomerId(id)}
        onNewSession={() => initNewSession(activeCustomerId)}
        onOpenAnalytics={() => setIsAnalyticsModalOpen(true)}
      />

      {/* Main Content: Sidebar + Chat Area */}
      <main className="main-content">
        <Sidebar
          profile={customerProfile}
          onSelectOrder={(orderId) => {
            handleSendMessage(`Where is my order #${orderId}?`);
          }}
        />

        <ChatArea
          messages={messages}
          isWaiting={isWaiting}
          suggestedActions={suggestedActions}
          escalationTicketId={escalationTicketId}
          inputValue={inputValue}
          onInputChange={setInputValue}
          onSendMessage={handleSendMessage}
          onSelectAction={(action) => handleSendMessage(action)}
          onFeedback={handleFeedback}
          feedbackState={feedbackState}
          onOrderCancelled={handleOrderCancelled}
        />
      </main>

      {/* Feedback Modal */}
      <FeedbackModal
        isOpen={isFeedbackModalOpen}
        onClose={() => setIsFeedbackModalOpen(false)}
        feedbackTarget={feedbackTarget}
        onSuccess={handleFeedbackModalSuccess}
      />

      {/* Analytics Modal */}
      <AnalyticsModal
        isOpen={isAnalyticsModalOpen}
        onClose={() => setIsAnalyticsModalOpen(false)}
      />
    </div>
  );
}
