"""
Background Pipeline Job Queue
Executes indexing jobs in a ThreadPoolExecutor without blocking FastAPI routes.
"""

import time
import os
import concurrent.futures
from typing import Dict, Any, Optional
from backend.db import db_manager
from backend.pipeline.pdf_extractor import pdf_extractor
from backend.embeddings.encoder import encoder_instance
from backend.embeddings.vector_store import vector_store

class JobQueue:
    def __init__(self, max_workers: int = 4):
        self.executor = concurrent.futures.ThreadPoolExecutor(max_workers=max_workers)
        self.pending_jobs: set = set()

    def enqueue_document(self, document_id: str):
        """Enqueue document for background extraction & indexing."""
        if document_id in self.pending_jobs:
            return
        self.pending_jobs.add(document_id)
        self.executor.submit(self._process_document, document_id)

    def _process_document(self, document_id: str):
        try:
            # 1. Set status processing
            with db_manager.get_connection() as conn:
                conn.execute("UPDATE documents SET status='processing' WHERE id=?", (document_id,))
                conn.commit()

                cursor = conn.cursor()
                cursor.execute("SELECT path FROM documents WHERE id=?", (document_id,))
                row = cursor.fetchone()
                if not row or not os.path.exists(row["path"]):
                    conn.execute("UPDATE documents SET status='error', error='File not found on disk' WHERE id=?", (document_id,))
                    conn.commit()
                    return
                doc_path = row["path"]

            # 2. Perform Extraction
            extracted = pdf_extractor.extract_document(doc_path, document_id)

            # 3. Write Extracted Data & Vector Embeddings Transactionally
            with db_manager.get_connection() as conn:
                # Clear existing cascade rows if re-indexing
                conn.execute("DELETE FROM pages WHERE document_id=?", (document_id,))
                conn.execute("DELETE FROM tables_extracted WHERE document_id=?", (document_id,))
                conn.execute("DELETE FROM images_extracted WHERE document_id=?", (document_id,))

                # Insert pages
                for p in extracted["pages"]:
                    conn.execute("""
                    INSERT INTO pages (id, document_id, page_number, width, height, has_text_layer)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """, (p["id"], p["document_id"], p["page_number"], p["width"], p["height"], p["has_text_layer"]))

                # Insert paragraphs
                for pr in extracted["paragraphs"]:
                    conn.execute("""
                    INSERT INTO paragraphs (id, document_id, page_id, heading, text, position_json, seq)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (pr["id"], pr["document_id"], pr["page_id"], pr["heading"], pr["text"], pr["position_json"], pr["seq"]))

                # Insert tables
                for t in extracted["tables"]:
                    conn.execute("""
                    INSERT INTO tables_extracted (id, document_id, page_number, headers_json, rows_json)
                    VALUES (?, ?, ?, ?, ?)
                    """, (t["id"], t["document_id"], t["page_number"], t["headers_json"], t["rows_json"]))

                # Insert images
                for img in extracted["images"]:
                    conn.execute("""
                    INSERT INTO images_extracted (id, document_id, page_number, name, width, height, cache_path)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    """, (img["id"], img["document_id"], img["page_number"], img["name"], img["width"], img["height"], img["cache_path"]))

                # Update document status to indexed
                now = time.time()
                conn.execute("""
                UPDATE documents SET
                    status='indexed',
                    page_count=?,
                    indexed_at=?,
                    error=NULL
                WHERE id=?
                """, (extracted["page_count"], now, document_id))

                conn.commit()

            # 4. Generate & Store Vector Embeddings for Paragraphs
            if extracted["paragraphs"]:
                texts = [pr["text"] for pr in extracted["paragraphs"]]
                vectors = encoder_instance.encode(texts)
                for idx, pr in enumerate(extracted["paragraphs"]):
                    vector_store.upsert(pr["id"], vectors[idx])

        except Exception as e:
            print(f"Error processing document {document_id}: {e}")
            with db_manager.get_connection() as conn:
                conn.execute("UPDATE documents SET status='error', error=? WHERE id=?", (str(e), document_id))
                conn.commit()

        finally:
            self.pending_jobs.discard(document_id)

pipeline_queue = JobQueue()
