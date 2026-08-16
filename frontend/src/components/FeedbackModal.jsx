import React, { useState } from 'react';
import { X } from 'lucide-react';
import { api } from '../services/api';

export default function FeedbackModal({ isOpen, onClose, feedbackTarget, onSuccess }) {
  const [category, setCategory] = useState('Inaccurate Policy');
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);

  if (!isOpen || !feedbackTarget) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitting(true);
    try {
      await api.submitFeedback({
        sessionId: feedbackTarget.sessionId,
        messageId: feedbackTarget.messageId,
        rating: -1,
        comment: comment.trim() || null,
        dislikedCategory: category,
      });
      if (onSuccess) onSuccess(feedbackTarget.messageId);
      onClose();
    } catch (err) {
      alert('Failed to submit review: ' + err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-card">
        <div className="modal-header">
          <h2>Help Us Improve</h2>
          <button className="close-modal-btn" onClick={onClose}>
            <X size={20} />
          </button>
        </div>
        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div className="form-group">
            <label htmlFor="feedbackCategory">What went wrong with this answer?</label>
            <select
              id="feedbackCategory"
              className="form-select"
              value={category}
              onChange={(e) => setCategory(e.target.value)}
            >
              <option value="Inaccurate Policy">Inaccurate Policy Information</option>
              <option value="Unhelpful">Did Not Answer My Question</option>
              <option value="Rude Tone">Unfriendly or Impolite Tone</option>
              <option value="Other">Other / General Dissatisfaction</option>
            </select>
          </div>

          <div className="form-group">
            <label htmlFor="feedbackComment">Additional Details (Optional):</label>
            <textarea
              id="feedbackComment"
              className="form-textarea"
              placeholder="Tell us what you expected..."
              value={comment}
              onChange={(e) => setComment(e.target.value)}
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: 10, marginTop: 10 }}>
            <button type="button" className="btn btn-secondary" onClick={onClose} disabled={submitting}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Submitting...' : 'Submit Review'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
