import React, { useRef, useEffect } from 'react';
import { Send } from 'lucide-react';
import MessageBubble from './MessageBubble';
import EscalationBanner from './EscalationBanner';

export default function ChatArea({
  messages,
  isWaiting,
  suggestedActions,
  escalationTicketId,
  inputValue,
  onInputChange,
  onSendMessage,
  onSelectAction,
  onFeedback,
  feedbackState,
  onOrderCancelled,
}) {
  const messagesEndRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isWaiting]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!inputValue.trim() || isWaiting) return;
    onSendMessage(inputValue.trim());
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  return (
    <section className="chat-section">
      {/* Escalation Notification Banner */}
      <EscalationBanner ticketId={escalationTicketId} />

      {/* Messages Scroll Timeline */}
      <div className="chat-messages">
        {messages.map((msg) => (
          <MessageBubble
            key={msg.id || msg.timestamp || Math.random()}
            message={msg}
            onFeedback={onFeedback}
            feedbackState={feedbackState}
            onOrderCancelled={onOrderCancelled}
          />
        ))}

        {/* Typing / Reasoning Indicator */}
        {isWaiting && (
          <div className="typing-indicator">
            <div className="typing-dot" />
            <div className="typing-dot" />
            <div className="typing-dot" />
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Bottom Bar: Action Chips & Input Form */}
      <div className="chat-bottom-bar">
        {suggestedActions && suggestedActions.length > 0 && (
          <div className="suggested-actions">
            {suggestedActions.map((action, idx) => (
              <button
                key={idx}
                className="action-chip"
                onClick={() => onSelectAction(action)}
              >
                {action}
              </button>
            ))}
          </div>
        )}

        <form onSubmit={handleSubmit} className="input-form">
          <textarea
            className="chat-input"
            rows="1"
            placeholder="Ask a question, track an order (e.g. #ORD-48201), or request live support..."
            value={inputValue}
            onChange={(e) => onInputChange(e.target.value)}
            onKeyDown={handleKeyDown}
          />
          <button
            type="submit"
            className="send-btn"
            disabled={!inputValue.trim() || isWaiting}
            title="Send message"
          >
            <Send size={16} />
          </button>
        </form>
      </div>
    </section>
  );
}
