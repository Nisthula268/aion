"""
Watchdog File Monitoring Module (with safe fallback if watchdog not installed)
Monitors active root directories for create/modify/delete/rename events.
"""

import time
from pathlib import Path
from backend.config import config_manager
from backend.db import db_manager
from backend.scanner import workspace_scanner

try:
    from watchdog.observers import Observer
    from watchdog.events import FileSystemEventHandler

    class WorkspaceWatchHandler(FileSystemEventHandler):
        def __init__(self, root_obj: dict):
            self.root = root_obj

        def on_created(self, event):
            if not event.is_directory and event.src_path.lower().endswith(".pdf"):
                self._log_event(event.src_path, "created")
                workspace_scanner.scan_root(self.root)

        def on_modified(self, event):
            if not event.is_directory and event.src_path.lower().endswith(".pdf"):
                self._log_event(event.src_path, "modified")
                workspace_scanner.scan_root(self.root)

        def on_deleted(self, event):
            if not event.is_directory and event.src_path.lower().endswith(".pdf"):
                self._log_event(event.src_path, "deleted")
                with db_manager.get_connection() as conn:
                    conn.execute("DELETE FROM documents WHERE path=?", (event.src_path,))
                    conn.commit()

        def on_moved(self, event):
            if not event.is_directory and event.dest_path.lower().endswith(".pdf"):
                self._log_event(event.dest_path, "moved")
                new_name = Path(event.dest_path).name
                with db_manager.get_connection() as conn:
                    conn.execute("UPDATE documents SET path=?, name=? WHERE path=?", (event.dest_path, new_name, event.src_path))
                    conn.commit()

        def _log_event(self, path: str, event_type: str):
            try:
                with db_manager.get_connection() as conn:
                    conn.execute("""
                    INSERT INTO watch_events (path, event_type, detected_at)
                    VALUES (?, ?, ?)
                    """, (path, event_type, time.time()))
                    conn.commit()
            except Exception:
                pass

    class WorkspaceWatcher:
        def __init__(self):
            self.observer = Observer()
            self.active_watches = {}

        def start(self):
            roots = config_manager.get_roots()
            for r in roots:
                p = Path(r["path"])
                if p.exists() and p.is_dir() and r["id"] not in self.active_watches:
                    handler = WorkspaceWatchHandler(r)
                    watch = self.observer.schedule(handler, str(p.resolve()), recursive=True)
                    self.active_watches[r["id"]] = watch

            try:
                self.observer.start()
            except RuntimeError:
                pass

        def stop(self):
            try:
                self.observer.stop()
                self.observer.join()
            except Exception:
                pass

except ImportError:
    # Safe Fallback when watchdog package is not installed
    class WorkspaceWatcher:
        def start(self):
            pass
        def stop(self):
            pass

workspace_watcher = WorkspaceWatcher()
