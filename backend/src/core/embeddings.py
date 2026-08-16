import sys
import numpy as np
from pathlib import Path

# Ensure backend directory is in sys.path when script is executed directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from typing import List, Union
from src.config import settings

_embedder_instance = None

class EmbeddingManager:
    def __init__(self, model_name: str = None):
        self.model_name = model_name or settings.EMBEDDING_MODEL
        self._model = None

    @property
    def model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._model = SentenceTransformer(self.model_name)
            except Exception as e:
                print(f"Warning: Could not load SentenceTransformer '{self.model_name}'. Error: {e}")
                self._model = None
        return self._model

    def encode(self, texts: Union[str, List[str]], normalize_embeddings: bool = True) -> np.ndarray:
        """Encode string or list of strings into dense vectors."""
        if isinstance(texts, str):
            texts = [texts]
            
        if self.model is not None:
            embeddings = self.model.encode(
                texts,
                normalize_embeddings=normalize_embeddings,
                show_progress_bar=False
            )
            return np.array(embeddings, dtype=np.float32)
        else:
            # Fallback deterministic pseudo-embedding (for keyless/test fallback)
            # Dimension: 384
            dim = 384
            vecs = []
            for text in texts:
                vec = np.zeros(dim, dtype=np.float32)
                for i, char in enumerate(text.lower()):
                    idx = (ord(char) * 31 + i * 17) % dim
                    vec[idx] += 1.0
                norm = np.linalg.norm(vec)
                if norm > 0 and normalize_embeddings:
                    vec = vec / norm
                vecs.append(vec)
            return np.array(vecs, dtype=np.float32)

    def encode_query(self, query: str) -> np.ndarray:
        """Encode a single query string into a 1D vector (dim=384)."""
        res = self.encode([query], normalize_embeddings=True)
        return res[0]

def get_embedder() -> EmbeddingManager:
    global _embedder_instance
    if _embedder_instance is None:
        _embedder_instance = EmbeddingManager()
    return _embedder_instance

