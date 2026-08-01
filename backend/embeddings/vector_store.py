"""
SQLite Matrix Vector Store Implementation
Provides fast NumPy matrix cosine similarity search over packed float32 BLOB vectors.
"""

import numpy as np
import sqlite3
from typing import List, Tuple, Dict, Any, Optional
from backend.db import db_manager
from backend.embeddings.encoder import encoder_instance

class SQLiteVectorStore:
    def __init__(self):
        self.model_name = encoder_instance.model_name

    def upsert(self, paragraph_id: str, vector: np.ndarray):
        """Store or update vector embedding for a paragraph."""
        vector_bytes = vector.astype(np.float32).tobytes()
        with db_manager.get_connection() as conn:
            conn.execute("""
            INSERT INTO embeddings (paragraph_id, model, vector)
            VALUES (?, ?, ?)
            ON CONFLICT(paragraph_id) DO UPDATE SET
                model=excluded.model,
                vector=excluded.vector
            """, (paragraph_id, self.model_name, vector_bytes))
            conn.commit()

    def delete(self, paragraph_id: str):
        """Delete embedding by paragraph ID."""
        with db_manager.get_connection() as conn:
            conn.execute("DELETE FROM embeddings WHERE paragraph_id=?", (paragraph_id,))
            conn.commit()

    def search(self, query: str, top_k: int = 8, document_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Embed query and perform batched cosine similarity search against stored paragraph vectors."""
        query_vec = encoder_instance.encode([query])[0]

        with db_manager.get_connection() as conn:
            cursor = conn.cursor()

            if document_id:
                query_str = """
                SELECT e.paragraph_id, e.vector, p.document_id, p.page_id, p.heading, p.text, p.seq, d.name as doc_name, pg.page_number
                FROM embeddings e
                JOIN paragraphs p ON e.paragraph_id = p.id
                JOIN documents d ON p.document_id = d.id
                JOIN pages pg ON p.page_id = pg.id
                WHERE p.document_id = ?
                """
                cursor.execute(query_str, (document_id,))
            else:
                query_str = """
                SELECT e.paragraph_id, e.vector, p.document_id, p.page_id, p.heading, p.text, p.seq, d.name as doc_name, pg.page_number
                FROM embeddings e
                JOIN paragraphs p ON e.paragraph_id = p.id
                JOIN documents d ON p.document_id = d.id
                JOIN pages pg ON p.page_id = pg.id
                """
                cursor.execute(query_str)

            rows = cursor.fetchall()
            if not rows:
                return []

            para_ids = []
            vectors = []
            metadata = []

            for row in rows:
                vec = np.frombuffer(row["vector"], dtype=np.float32)
                if vec.shape[0] == query_vec.shape[0]:
                    para_ids.append(row["paragraph_id"])
                    vectors.append(vec)
                    metadata.append({
                        "paragraph_id": row["paragraph_id"],
                        "document_id": row["document_id"],
                        "document_name": row["doc_name"],
                        "page": row["page_number"],
                        "heading": row["heading"],
                        "text": row["text"]
                    })

            if not vectors:
                return []

            matrix = np.array(vectors, dtype=np.float32)
            scores = np.dot(matrix, query_vec)

            top_indices = np.argsort(scores)[::-1][:top_k]

            results = []
            for idx in top_indices:
                hit = metadata[idx]
                hit["score"] = float(scores[idx])
                results.append(hit)

            return results

vector_store = SQLiteVectorStore()
