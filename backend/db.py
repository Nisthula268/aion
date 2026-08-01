"""
SQLite Workspace Database Manager (workspace.db, WAL mode)
Stores metadata, pages, paragraphs, extracted tables/images, and vector embeddings.
"""

import sqlite3
import os
from pathlib import Path
from typing import List, Dict, Any, Optional

DB_FILE = Path(__file__).parent / "workspace.db"

class DatabaseManager:
    def __init__(self):
        self.db_path = str(DB_FILE.resolve())
        self.init_db()

    def get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        # Enable WAL mode for high performance concurrent reads/writes
        conn.execute("PRAGMA journal_mode=WAL;")
        conn.execute("PRAGMA foreign_keys=ON;")
        return conn

    def init_db(self):
        """Create database tables if they do not exist."""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            
            # Roots table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS roots (
                id          TEXT PRIMARY KEY,
                name        TEXT NOT NULL,
                path        TEXT NOT NULL UNIQUE,
                category    TEXT NOT NULL DEFAULT 'Custom'
            );
            """)

            # Documents table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id           TEXT PRIMARY KEY,
                root_id      TEXT NOT NULL,
                path         TEXT NOT NULL UNIQUE,
                name         TEXT NOT NULL,
                ext          TEXT NOT NULL,
                size_bytes   INTEGER DEFAULT 0,
                modified_at  REAL DEFAULT 0.0,
                indexed_at   REAL,
                page_count   INTEGER DEFAULT 0,
                status       TEXT NOT NULL DEFAULT 'pending',
                error        TEXT,
                FOREIGN KEY(root_id) REFERENCES roots(id) ON DELETE CASCADE
            );
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_documents_root ON documents(root_id);")
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_documents_status ON documents(status);")

            # Pages table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS pages (
                id           TEXT PRIMARY KEY,
                document_id  TEXT NOT NULL,
                page_number  INTEGER NOT NULL,
                width        REAL DEFAULT 0.0,
                height       REAL DEFAULT 0.0,
                has_text_layer INTEGER NOT NULL DEFAULT 1,
                FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
            );
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_pages_document ON pages(document_id);")

            # Paragraphs table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS paragraphs (
                id           TEXT PRIMARY KEY,
                document_id  TEXT NOT NULL,
                page_id      TEXT NOT NULL,
                heading      TEXT,
                text         TEXT NOT NULL,
                keywords     TEXT,
                position_json TEXT,
                seq          INTEGER NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE,
                FOREIGN KEY(page_id) REFERENCES pages(id) ON DELETE CASCADE
            );
            """)
            cursor.execute("CREATE INDEX IF NOT EXISTS idx_paragraphs_document ON paragraphs(document_id);")

            # Embeddings table
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS embeddings (
                paragraph_id TEXT PRIMARY KEY,
                model        TEXT NOT NULL,
                vector       BLOB NOT NULL,
                FOREIGN KEY(paragraph_id) REFERENCES paragraphs(id) ON DELETE CASCADE
            );
            """)

            # Extracted Tables
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS tables_extracted (
                id           TEXT PRIMARY KEY,
                document_id  TEXT NOT NULL,
                page_number  INTEGER NOT NULL,
                headers_json TEXT NOT NULL,
                rows_json    TEXT NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
            );
            """)

            # Extracted Images
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS images_extracted (
                id           TEXT PRIMARY KEY,
                document_id  TEXT NOT NULL,
                page_number  INTEGER NOT NULL,
                name         TEXT NOT NULL,
                width        INTEGER DEFAULT 0,
                height       INTEGER DEFAULT 0,
                cache_path   TEXT NOT NULL,
                FOREIGN KEY(document_id) REFERENCES documents(id) ON DELETE CASCADE
            );
            """)

            # Watch events logging
            cursor.execute("""
            CREATE TABLE IF NOT EXISTS watch_events (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                path         TEXT NOT NULL,
                event_type   TEXT NOT NULL,
                detected_at  REAL NOT NULL,
                processed_at REAL
            );
            """)

            conn.commit()

db_manager = DatabaseManager()
