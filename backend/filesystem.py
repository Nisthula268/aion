"""
AION Filesystem Access - Root Allowlist Sandbox
Enforces security boundary so operations never touch unauthorized system directories.
"""

import os
from pathlib import Path
from typing import List, Dict, Any
from backend.config import config_manager

class FilesystemSandbox:
    @staticmethod
    def is_path_allowed(target_path: str) -> bool:
        """Verify that resolved target_path is within or equal to an approved root folder."""
        try:
            resolved_target = Path(target_path).resolve()
        except Exception:
            return False

        allowed_roots = config_manager.get_roots()
        for root in allowed_roots:
            try:
                resolved_root = Path(root["path"]).resolve()
                if resolved_target == resolved_root or resolved_root in resolved_target.parents:
                    return True
            except Exception:
                continue
        return False

    @staticmethod
    def assert_path_allowed(target_path: str):
        """Raise PermissionError if path is outside approved roots."""
        if not FilesystemSandbox.is_path_allowed(target_path):
            raise PermissionError(f"Access denied: Path '{target_path}' is outside approved workspace roots.")

    @staticmethod
    def list_directory(target_path: str) -> List[Dict[str, Any]]:
        """List files & subdirectories within a sandboxed path."""
        FilesystemSandbox.assert_path_allowed(target_path)
        path = Path(target_path)

        if not path.exists() or not path.is_dir():
            raise FileNotFoundError(f"Directory not found: {target_path}")

        items = []
        for entry in path.iterdir():
            try:
                stat = entry.stat()
                items.append({
                    "name": entry.name,
                    "path": str(entry.resolve()),
                    "is_dir": entry.is_dir(),
                    "size_bytes": stat.st_size if not entry.is_dir() else 0,
                    "modified_at": stat.st_mtime,
                    "ext": entry.suffix.lower() if not entry.is_dir() else ""
                })
            except Exception:
                continue

        # Sort directories first, then files alphabetically
        return sorted(items, key=lambda x: (not x["is_dir"], x["name"].lower()))

    @staticmethod
    def read_file_bytes(target_path: str) -> bytes:
        """Read file contents safely."""
        FilesystemSandbox.assert_path_allowed(target_path)
        p = Path(target_path)
        if not p.exists() or not p.is_file():
            raise FileNotFoundError(f"File not found: {target_path}")
        return p.read_bytes()

    @staticmethod
    def write_file_bytes(target_path: str, data: bytes) -> str:
        """Write bytes to file safely."""
        FilesystemSandbox.assert_path_allowed(target_path)
        p = Path(target_path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        return str(p.resolve())

    @staticmethod
    def delete_path(target_path: str):
        """Delete file or directory safely."""
        FilesystemSandbox.assert_path_allowed(target_path)
        p = Path(target_path)
        if not p.exists():
            return
        if p.is_dir():
            import shutil
            shutil.rmtree(p)
        else:
            p.unlink()

fs_sandbox = FilesystemSandbox()
