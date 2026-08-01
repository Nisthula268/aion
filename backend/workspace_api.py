"""
Workspace API Interface
Exposes clean Python methods for workspace scanning, searching, document lookup, and file saving.
"""

from typing import Dict, Any, List, Optional
from backend.config import config_manager
from backend.filesystem import fs_sandbox
from backend.db import db_manager
from backend.scanner import workspace_scanner
from backend.embeddings.vector_store import vector_store
from backend.pipeline.queue import pipeline_queue

class WorkspaceAPI:
    def scan_workspace(self, root_id: Optional[str] = None) -> Dict[str, int]:
        """Perform full or incremental workspace scan."""
        if root_id:
            for r in config_manager.get_roots():
                if r["id"] == root_id:
                    return workspace_scanner.scan_root(r)
            return {"scanned": 0, "enqueued": 0}
        return workspace_scanner.full_scan()

    def get_status(self) -> Dict[str, Any]:
        """Get overall workspace indexing status."""
        with db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT COUNT(*) as total FROM documents")
            total = cursor.fetchone()["total"]

            cursor.execute("SELECT COUNT(*) as pending FROM documents WHERE status='pending' OR status='processing'")
            pending = cursor.fetchone()["pending"]

            cursor.execute("SELECT COUNT(*) as indexed FROM documents WHERE status='indexed'")
            indexed = cursor.fetchone()["indexed"]

            cursor.execute("SELECT COUNT(*) as errors FROM documents WHERE status='error'")
            errors = cursor.fetchone()["errors"]

            return {
                "scanning": len(pipeline_queue.pending_jobs) > 0,
                "total": total,
                "pending": pending,
                "indexed": indexed,
                "errors": errors
            }

    def get_document(self, document_id: str) -> Optional[Dict[str, Any]]:
        """Fetch document metadata, pages, paragraphs, tables, and images."""
        with db_manager.get_connection() as conn:
            cursor = conn.cursor()
            cursor.execute("SELECT * FROM documents WHERE id=?", (document_id,))
            doc_row = cursor.fetchone()
            if not doc_row:
                return None

            doc = dict(doc_row)

            # Pages
            cursor.execute("SELECT * FROM pages WHERE document_id=? ORDER BY page_number ASC", (document_id,))
            doc["pages"] = [dict(r) for r in cursor.fetchall()]

            # Paragraphs
            cursor.execute("SELECT * FROM paragraphs WHERE document_id=? ORDER BY page_id ASC, seq ASC", (document_id,))
            doc["paragraphs"] = [dict(r) for r in cursor.fetchall()]

            # Tables
            cursor.execute("SELECT * FROM tables_extracted WHERE document_id=? ORDER BY page_number ASC", (document_id,))
            doc["tables"] = [dict(r) for r in cursor.fetchall()]

            # Images
            cursor.execute("SELECT * FROM images_extracted WHERE document_id=? ORDER BY page_number ASC", (document_id,))
            doc["images"] = [dict(r) for r in cursor.fetchall()]

            return doc

    def search(self, query: str, top_k: int = 8, document_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """Perform semantic search across workspace paragraphs."""
        return vector_store.search(query, top_k=top_k, document_id=document_id)

    def save_generated_document(self, target_folder_path: str, filename: str, pdf_bytes: bytes) -> Dict[str, Any]:
        """Save AI-generated or edited PDF to disk and trigger immediate indexing."""
        clean_folder = target_folder_path.rstrip('/\\')
        target_path = f"{clean_folder}/{filename}"
        saved_path = fs_sandbox.write_file_bytes(target_path, pdf_bytes)

        # Trigger quick scan
        workspace_scanner.full_scan()

        return {
            "name": filename,
            "path": saved_path
        }

workspace_api = WorkspaceAPI()
