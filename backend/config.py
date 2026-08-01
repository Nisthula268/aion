"""
AION Workspace Config & Root Folder Management
Detects OS user paths and manages sandboxed root directories.
"""

import os
import json
import platform
from pathlib import Path
from typing import List, Dict, Any

CONFIG_FILE = Path(__file__).parent / "config.json"

class ConfigManager:
    def __init__(self):
        self.roots: List[Dict[str, str]] = []
        self.load_config()

    def detect_os_suggestions(self) -> List[Dict[str, Any]]:
        """Detect standard OS user directories for one-click root addition."""
        home = Path.home()
        system = platform.system()

        suggestions = []
        
        standard_dirs = [
            ("Desktop", home / "Desktop"),
            ("Documents", home / "Documents"),
            ("Downloads", home / "Downloads"),
            ("Pictures", home / "Pictures"),
        ]

        # Windows OneDrive check
        onedrive_env = os.environ.get("OneDrive")
        if onedrive_env and Path(onedrive_env).exists():
            standard_dirs.append(("OneDrive", Path(onedrive_env)))

        # Projects directory check
        projects_dir = home / "Projects"
        if projects_dir.exists():
            standard_dirs.append(("Projects", projects_dir))

        for label, path_obj in standard_dirs:
            exists = path_obj.exists()
            suggestions.append({
                "label": label,
                "path": str(path_obj.resolve()),
                "category": label if label in ["Desktop", "Documents", "Downloads", "Pictures", "OneDrive", "Projects"] else "Custom",
                "exists": exists,
                "is_added": any(r["path"] == str(path_obj.resolve()) for r in self.roots)
            })

        return suggestions

    def load_config(self):
        """Load roots from config.json or initialize with defaults."""
        if CONFIG_FILE.exists():
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    self.roots = data.get("roots", [])
            except Exception as e:
                print(f"Error loading config.json: {e}")
                self.roots = []
        
        # If roots empty, auto-add default Documents & Desktop if exist
        if not self.roots:
            suggestions = self.detect_os_suggestions()
            for sug in suggestions:
                if sug["exists"] and sug["label"] in ["Documents", "Desktop"]:
                    self.add_root(sug["label"], sug["path"], sug["category"])

    def save_config(self):
        """Save active roots to config.json."""
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump({"roots": self.roots}, f, indent=2)

    def add_root(self, name: str, path: str, category: str = "Custom") -> Dict[str, str]:
        """Add a root directory after resolving path."""
        resolved = str(Path(path).resolve())
        if not Path(resolved).exists():
            raise ValueError(f"Target directory does not exist: {path}")

        # Avoid duplicates
        for r in self.roots:
            if r["path"] == resolved:
                return r

        root_id = f"root_{len(self.roots) + 1}_{int(Path(resolved).stat().st_mtime)}"
        root_obj = {
            "id": root_id,
            "name": name,
            "path": resolved,
            "category": category
        }
        self.roots.append(root_obj)
        self.save_config()
        return root_obj

    def remove_root(self, root_id_or_path: str):
        """Remove a root directory."""
        self.roots = [r for r in self.roots if r["id"] != root_id_or_path and r["path"] != root_id_or_path]
        self.save_config()

    def get_roots(self) -> List[Dict[str, str]]:
        return self.roots

config_manager = ConfigManager()
