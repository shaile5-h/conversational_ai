import sys
import json
import re
from pathlib import Path

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from typing import List, Dict, Any
from src.config import settings

# Common e-commerce question paraphrase templates
PARAPHRASE_PATTERNS = {
    "track": ["Where is my package?", "Track my shipment", "Check order status", "Find my delivery"],
    "return": ["How do I return this item?", "Return policy window", "Send back a product", "Can I return an item?"],
    "refund": ["When will I get my refund?", "How long does a refund take?", "Money back timeline", "Where is my refund?"],
    "shipping": ["How long does shipping take?", "Delivery time and cost", "When will my package arrive?", "Shipping options"],
    "cancel": ["Cancel my order", "Can I cancel an item?", "Stop my order before shipping", "How to cancel purchase"],
    "exchange": ["Exchange for different size", "Swap item for different color", "How to make an exchange", "Exchange policy"],
    "payment": ["Payment declined at checkout", "Payment methods accepted", "Can I pay with PayPal or Apple Pay?", "Billing issues"],
    "size": ["Size guide and measurements", "How does this clothing fit?", "Sizing chart", "Does it fit true to size?"],
    "password": ["Forgot password reset", "Change account password", "Cannot login to account", "Reset password link"],
    "escalate": ["Speak with a human agent", "Customer service phone number", "Talk to a real representative", "Contact live support"],
    "damage": ["Item arrived broken or damaged", "Defective product replacement", "Damaged shipment claim", "Received wrong item"],
    "discount": ["Promo code not working", "How to apply discount voucher", "Student discount", "First order discount code"]
}

def clean_text(text: str) -> str:
    """Normalize text: strip unicode anomalies, clean whitespace, and standardize quotes."""
    if not text:
        return ""
    # Standardize curly quotes and apostrophes
    text = text.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    text = text.replace("—", " - ").replace("–", " - ").replace("‚Äô", "'").replace("‚Äì", " - ")
    # Replace multiple whitespaces and tabs with single space
    text = re.sub(r'\s+', ' ', text).strip()
    return text

def extract_keywords(question: str, category: str) -> List[str]:
    """Extract search keyword tokens from question and category."""
    stop_words = {
        "a", "an", "the", "and", "or", "but", "if", "because", "as", "what", "which",
        "this", "that", "these", "those", "then", "just", "so", "than", "such", "both",
        "through", "about", "for", "is", "of", "while", "during", "to", "from", "in",
        "out", "on", "off", "again", "further", "then", "once", "here", "there", "when",
        "where", "why", "how", "all", "any", "both", "each", "few", "more", "most",
        "other", "some", "such", "no", "nor", "not", "only", "own", "same", "so", "than",
        "too", "very", "can", "will", "do", "don't", "does", "doesn't", "my", "your", "i", "me", "we"
    }
    raw_words = re.findall(r'\b[a-zA-Z0-9_\-\$]+\b', (question + " " + category).lower())
    keywords = [w for w in raw_words if len(w) > 2 and w not in stop_words]
    # Deduplicate while preserving order
    return list(dict.fromkeys(keywords))

def generate_synthetic_queries(question: str, category: str) -> List[str]:
    """Generate 2-3 synthetic paraphrases for question expansion."""
    q_lower = question.lower()
    paraphrases = []
    
    for key, phrases in PARAPHRASE_PATTERNS.items():
        if key in q_lower or key in category.lower():
            for p in phrases:
                if p.lower() != q_lower and p not in paraphrases:
                    paraphrases.append(p)
                if len(paraphrases) >= 3:
                    break
        if len(paraphrases) >= 3:
            break
            
    if not paraphrases:
        paraphrases = [
            f"Tell me about {category.lower()}",
            f"Question regarding {clean_text(question)}"
        ]
        
    return paraphrases[:3]

def process_raw_faqs(raw_path: str, cleaned_path: str) -> List[Dict[str, Any]]:
    """Load raw FAQs, clean, enrich with metadata, and write out to cleaned_path."""
    raw_file = Path(raw_path)
    if not raw_file.exists():
        raise FileNotFoundError(f"Raw FAQs file not found at: {raw_path}")
        
    with open(raw_file, "r", encoding="utf-8") as f:
        raw_items = json.load(f)
        
    cleaned_items = []
    for idx, item in enumerate(raw_items, start=1):
        faq_id = f"FAQ-{idx:03d}"
        category = clean_text(item.get("category", "General"))
        question = clean_text(item.get("question", ""))
        answer = clean_text(item.get("answer", ""))
        
        keywords = extract_keywords(question, category)
        synthetic_queries = generate_synthetic_queries(question, category)
        
        # Combined search document string
        search_document = f"Category: {category}\nQuestion: {question}\nAnswer: {answer}\nKeywords: {', '.join(keywords)}"
        
        cleaned_faq = {
            "id": faq_id,
            "category": category,
            "question": question,
            "answer": answer,
            "keywords": keywords,
            "synthetic_queries": synthetic_queries,
            "search_document": search_document
        }
        cleaned_items.append(cleaned_faq)
        
    out_file = Path(cleaned_path)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(cleaned_items, f, indent=2, ensure_ascii=False)
        
    print(f"Successfully processed {len(cleaned_items)} FAQs to {cleaned_path}")
    return cleaned_items

if __name__ == "__main__":
    process_raw_faqs(settings.RAW_FAQS_PATH, settings.CLEANED_FAQS_PATH)
