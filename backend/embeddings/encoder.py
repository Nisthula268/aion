"""
Embedding Vector Encoder
Wraps SentenceTransformer ('all-MiniLM-L6-v2', 384-dim) or lightweight hash vector fallback.
"""

import numpy as np
import math

class VectorEncoder:
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.model = None
        self._try_load_model()

    def _try_load_model(self):
        try:
            from sentence_transformers import SentenceTransformer
            self.model = SentenceTransformer(self.model_name)
        except Exception:
            self.model = None

    def encode(self, texts: list[str]) -> np.ndarray:
        """Encode list of text strings into (N, 384) float32 normalized vectors."""
        if not texts:
            return np.zeros((0, 384), dtype=np.float32)

        if self.model is not None:
            try:
                embeddings = self.model.encode(texts, convert_to_numpy=True)
                # Normalize
                norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
                norms[norms == 0] = 1.0
                return (embeddings / norms).astype(np.float32)
            except Exception:
                pass

        # Lightweight fast deterministic TF-IDF feature hash vector encoder (384-dim)
        vectors = []
        for text in texts:
            vec = np.zeros(384, dtype=np.float32)
            words = text.lower().split()
            for w in words:
                h = abs(hash(w)) % 384
                vec[h] += 1.0
            norm = np.linalg.norm(vec)
            if norm > 0:
                vec = vec / norm
            vectors.append(vec)
        return np.array(vectors, dtype=np.float32)

encoder_instance = VectorEncoder()
