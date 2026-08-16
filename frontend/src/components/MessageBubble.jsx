import React from 'react';
import { ThumbsUp, ThumbsDown, Zap, Clock } from 'lucide-react';
import OrderCard from './OrderCard';
import SourcesAccordion from './SourcesAccordion';

// Lightweight Markdown Formatter
function renderMarkdown(text) {
  if (!text) return null;
  const lines = text.split('\n');

  return lines.map((line, idx) => {
    // Process code spans
    let formatted = line.replace(/`([^`]+)`/g, '<code>$1</code>');
    // Process bold
    formatted = formatted.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

    if (line.trim().startsWith('- ') || line.trim().startsWith('* ')) {
      return (
        <li
          key={idx}
          dangerouslySetInnerHTML={{ __html: formatted.trim().substring(2) }}
        />
      );
    }
    if (!line.trim()) {
      return <br key={idx} />;
    }
    return (
      <p
        key={idx}
        dangerouslySetInnerHTML={{ __html: formatted }}
        style={{ margin: '4px 0' }}
      />
    );
  });
}

export default function MessageBubble({
  message,
  onFeedback,
  feedbackState,
  onOrderCancelled,
}) {
  const isUser = message.sender === 'user';
  const currentFeedback = feedbackState[message.id];

  return (
    <div className={`message-row ${isUser ? 'user' : 'assistant'}`}>
      <div className="message-avatar">{isUser ? '👤' : '🤖'}</div>
      <div className="message-content-wrapper">
        <div className="message-bubble">
          {renderMarkdown(message.content)}

          {/* Embedded Order Card */}
          {message.orderDetails && (
            <OrderCard
              order={message.orderDetails}
              onCancelled={onOrderCancelled}
            />
          )}

          {/* Embedded Sources Accordion */}
          {message.retrievedSources && message.retrievedSources.length > 0 && (
            <SourcesAccordion sources={message.retrievedSources} />
          )}
        </div>

        {/* Metadata & Feedback actions for Assistant replies */}
        {!isUser && (
          <div className="message-meta-bar">
            {message.intent && (
              <span className="meta-tag">
                <Zap size={12} />
                <span>{message.intent}</span>
              </span>
            )}
            {message.responseTimeMs !== undefined && message.responseTimeMs > 0 && (
              <span className="meta-tag">
                <Clock size={12} />
                <span>{message.responseTimeMs}ms</span>
              </span>
            )}

            {message.id && (
              <div className="meta-feedback-actions">
                <button
                  className={`feedback-btn ${
                    currentFeedback === 1 ? 'active-positive' : ''
                  }`}
                  onClick={() => onFeedback(message.id, 1)}
                  disabled={currentFeedback !== undefined}
                  title="Helpful answer"
                >
                  <ThumbsUp size={13} />
                </button>
                <button
                  className={`feedback-btn ${
                    currentFeedback === -1 ? 'active-negative' : ''
                  }`}
                  onClick={() => onFeedback(message.id, -1)}
                  disabled={currentFeedback !== undefined}
                  title="Not helpful"
                >
                  <ThumbsDown size={13} />
                </button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
