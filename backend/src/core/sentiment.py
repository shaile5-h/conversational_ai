import sys
import re
from pathlib import Path
from typing import List, Dict, Any, Tuple, Optional
from pydantic import BaseModel, Field

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
except ImportError:
    SentimentIntensityAnalyzer = None


LABEL_POSITIVE = "POSITIVE"
LABEL_NEUTRAL = "NEUTRAL"
LABEL_FRUSTRATED = "FRUSTRATED"
LABEL_CRITICAL_ANGRY = "CRITICAL_ANGRY"


class SentimentResult(BaseModel):
    """Structured output of sentiment and customer frustration detection."""
    compound_score: float = Field(..., description="VADER compound score from -1.0 to +1.0")
    pos_score: float = Field(default=0.0)
    neg_score: float = Field(default=0.0)
    neu_score: float = Field(default=1.0)
    sentiment_label: str = Field(..., description="POSITIVE, NEUTRAL, FRUSTRATED, or CRITICAL_ANGRY")
    is_frustrated: bool = Field(default=False)
    is_critical: bool = Field(default=False)
    caps_ratio: float = Field(default=0.0, description="Proportion of uppercase letters")
    exclamation_count: int = Field(default=0)
    frustration_reasons: List[str] = Field(default_factory=list)


class SentimentDetector:
    """
    Multidimensional Sentiment & Frustration Analyzer.
    Combines VADER lexicon scoring with frustration keyword heuristics,
    capitalization ratio, and aggressive punctuation patterns.
    """

    def __init__(self):
        if SentimentIntensityAnalyzer is not None:
            self._vader = SentimentIntensityAnalyzer()
        else:
            self._vader = None

        # Critical keywords indicating severe dissatisfaction, legal/fraud threats, or financial chargebacks
        self.critical_keywords = [
            "scam", "fraud", "lawsuit", "lawyer", "sue", "police", "stole", "steal",
            "stolen", "cheat", "robbery", "illegal", "dispute charge", "chargeback",
            "attorney", "unlawful", "court", "better business bureau", "bbb"
        ]

        # Frustration keywords indicating high customer annoyance or poor experience
        self.frustration_keywords = [
            "unacceptable", "terrible", "horrible", "worst", "awful", "ridiculous",
            "angry", "furious", "hate", "disaster", "useless", "garbage", "trash",
            "pathetic", "incompetent", "sick of", "waste of time", "fed up", "rip off",
            "ripoff", "broken", "damaged", "lying", "lied", "never buying", "screw you",
            "give me my money", "fail", "failed", "disappointed", "annoying", "annoyed"
        ]

    def _fallback_vader_score(self, text: str) -> Dict[str, float]:
        """Simple fallback lexical polarity calculation if vaderSentiment is unavailable."""
        pos_words = {"great", "good", "love", "thanks", "thank", "excellent", "awesome", "helpful", "perfect", "fast"}
        neg_words = {"bad", "poor", "slow", "broken", "late", "wrong", "hate", "terrible", "awful", "worst", "angry"}
        
        words = re.findall(r'\b\w+\b', text.lower())
        if not words:
            return {"compound": 0.0, "pos": 0.0, "neg": 0.0, "neu": 1.0}

        pos_count = sum(1 for w in words if w in pos_words)
        neg_count = sum(1 for w in words if w in neg_words)
        total = max(len(words), 1)

        diff = (pos_count - neg_count) / total
        compound = float(max(-1.0, min(1.0, diff * 3.0)))

        return {
            "compound": compound,
            "pos": pos_count / total,
            "neg": neg_count / total,
            "neu": (total - pos_count - neg_count) / total
        }

    def analyze(self, text: str) -> SentimentResult:
        """
        Analyze text to produce a complete SentimentResult.
        """
        clean_text = text.strip()
        if not clean_text:
            return SentimentResult(
                compound_score=0.0,
                sentiment_label=LABEL_NEUTRAL
            )

        # 1. Compute VADER polarity scores
        if self._vader is not None:
            scores = self._vader.polarity_scores(clean_text)
        else:
            scores = self._fallback_vader_score(clean_text)

        compound = float(scores.get("compound", 0.0))
        pos = float(scores.get("pos", 0.0))
        neg = float(scores.get("neg", 0.0))
        neu = float(scores.get("neu", 1.0))

        # 2. Capitalization and Punctuation Heuristics
        alpha_chars = [c for c in clean_text if c.isalpha()]
        upper_chars = [c for c in alpha_chars if c.isupper()]
        caps_ratio = (len(upper_chars) / len(alpha_chars)) if len(alpha_chars) >= 6 else 0.0

        exclamation_count = clean_text.count("!") + (clean_text.count("?") if clean_text.count("?") >= 2 else 0)

        # 3. Frustration and Critical Lexicon checks
        lower_text = clean_text.lower()
        matched_critical = [kw for kw in self.critical_keywords if kw in lower_text]
        matched_frustration = [kw for kw in self.frustration_keywords if kw in lower_text]

        reasons = []
        if matched_critical:
            reasons.append(f"Critical trigger words: {', '.join(matched_critical)}")
        if matched_frustration:
            reasons.append(f"Frustration words: {', '.join(matched_frustration)}")
        if caps_ratio > 0.45:
            reasons.append(f"High uppercase intensity ({caps_ratio:.0%})")
        if exclamation_count >= 3:
            reasons.append(f"Multiple exclamation/question marks ({exclamation_count})")

        # 4. Classification Rules
        is_critical = False
        is_frustrated = False
        label = LABEL_NEUTRAL

        if matched_critical or compound <= -0.60 or (compound <= -0.35 and (caps_ratio > 0.40 or exclamation_count >= 3)):
            label = LABEL_CRITICAL_ANGRY
            is_critical = True
            is_frustrated = True
        elif matched_frustration or compound <= -0.25 or (caps_ratio > 0.45 and compound < 0.0):
            label = LABEL_FRUSTRATED
            is_frustrated = True
        elif compound >= 0.25 and not matched_frustration and not matched_critical:
            label = LABEL_POSITIVE
        else:
            label = LABEL_NEUTRAL

        return SentimentResult(
            compound_score=compound,
            pos_score=pos,
            neg_score=neg,
            neu_score=neu,
            sentiment_label=label,
            is_frustrated=is_frustrated,
            is_critical=is_critical,
            caps_ratio=caps_ratio,
            exclamation_count=exclamation_count,
            frustration_reasons=reasons
        )

    def check_escalation_needed(
        self,
        recent_sentiments: List[SentimentResult],
        unresolved_count: int = 0
    ) -> Tuple[bool, str, str]:
        """
        Evaluate if conversational conditions warrant automatic human escalation.
        Returns: (should_escalate: bool, priority: str, reason: str)
        """
        if not recent_sentiments:
            return False, "LOW", ""

        latest = recent_sentiments[-1]

        # Rule 1: Immediate Critical Anger / Dispute
        if latest.is_critical:
            reason = "Critical customer dissatisfaction / legal dispute detected: " + "; ".join(latest.frustration_reasons)
            return True, "URGENT", reason

        # Rule 2: Consecutive Frustration (2+ turns)
        if len(recent_sentiments) >= 2:
            last_two = recent_sentiments[-2:]
            if all(s.is_frustrated for s in last_two):
                return True, "HIGH", "Customer exhibited repeated frustration over consecutive turns."

        # Rule 3: Repeated Unresolved Queries
        if unresolved_count >= 2:
            return True, "MEDIUM", f"Assistant unable to resolve inquiry after {unresolved_count} attempts."

        return False, "LOW", ""


_sentiment_detector_instance: Optional[SentimentDetector] = None

def get_sentiment_detector() -> SentimentDetector:
    """Singleton getter for SentimentDetector instance."""
    global _sentiment_detector_instance
    if _sentiment_detector_instance is None:
        _sentiment_detector_instance = SentimentDetector()
    return _sentiment_detector_instance
