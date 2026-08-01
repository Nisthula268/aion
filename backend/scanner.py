"""
Workspace Scanner Module
Full & incremental scanning of active workspace root folders.
"""

import os
import uuid
from pathlib import Path
from typing import Dict, Any, List
from backend.config import config_manager
from backend.db import db_manager
from backend.pipeline.queue import pipeline_queue

class WorkspaceScanner:
    @staticmethod
    def scan_root(root: Dict[str, str]) -> Dict[str, int]:
        """Scan a single root directory recursively."""
        root_id = root["id"]
        root_path = Path(root["path"])

        if not root_path.exists() or not root_path.is_dir():
            return {"scanned": 0, "enqueued": 0}

        scanned = 0
        enqueued = 0

        # Save root in DB if not present
        with db_manager.get_connection() as conn:
            conn.execute("""
            INSERT INTO roots (id, name, path, category)
            VALUES (?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name=excluded.name,
                path=excluded.path,
                category=excluded.category
            """, (root["id"], root["name"], root["path"], root.get("category", "Custom")))
            conn.commit()

        for dirpath, _, filenames in os.walk(root_path):
            for fname in filenames:
                if fname.lower().endswith(".pdf"):
                    fpath = str(Path(dirpath, fname).resolve())
                    try:
                        stat = os.stat(fpath)
                        mtime = stat.st_mtime
                        size_bytes = stat.st_size
                        scanned += 1

                        with db_manager.get_connection() as conn:
                            cursor = conn.cursor()
                            cursor.execute("SELECT id, modified_at, status FROM documents WHERE path=?", (fpath,))
                            row = cursor.fetchone()

                            if not row:
                                # New document
                                doc_id = f"doc_{uuid.uuid4().hex[:12]}"
                                conn.execute("""
                                INSERT INTO documents (id, root_id, path, name, ext, size_bytes, modified_at, status)
                                VALUES (?, ?, ?, ?, ?, ?, ?, 'pending')
                                """, (doc_id, root_id, fpath, fname, ".pdf", size_bytes, mtime))
                                conn.commit()
                                pipeline_queue.enqueue_document(doc_id)
                                enqueued += 1

                            elif row["modified_at"] < mtime or row["status"] == "pending":
                                # Updated document
                                doc_id = row["id"]
                                conn.execute("""
                                UPDATE documents SET
                                    size_bytes=?,
                                    modified_at=?,
                                    status='pending'
                                WHERE id=?
                                """, (size_bytes, mtime, doc_id))
                                conn.commit()
                                pipeline_queue.enqueue_document(doc_id)
                                enqueued += 1

                    except Exception as e:
                        print(f"Error scanning file {fpath}: {e}")

        return {"scanned": scanned, "enqueued": enqueued}

    @staticmethod
    def full_scan() -> Dict[str, int]:
        """Scan all active root folders."""
        roots = config_manager.get_roots()
        total_scanned = 0
        total_enqueued = 0

        for r in roots:
            res = WorkspaceScanner.scan_root(r)
            total_scanned += res["scanned"]
            total_enqueued += res["enqueued"]

        return {"scanned": total_scanned, "enqueued": total_enqueued}

workspace_scanner = WorkspaceScanner()
