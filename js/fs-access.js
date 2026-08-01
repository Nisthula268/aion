/**
 * File System API Adapter (Backend API Bridge)
 * Calls FastAPI backend routes /api/roots, /api/browse, /api/documents, and /api/search.
 */

export class FileSystemManager {
  constructor() {
    this.apiBase = '/api';
    this.currentPath = null;
  }

  hasNativeFSSupport() {
    return true; // Native backend access enabled
  }

  async getRoots() {
    try {
      const res = await fetch(`${this.apiBase}/roots`);
      const data = await res.json();
      return data.roots || [];
    } catch (e) {
      return [];
    }
  }

  async getRootSuggestions() {
    try {
      const res = await fetch(`${this.apiBase}/roots/suggestions`);
      const data = await res.json();
      return data.suggestions || [];
    } catch (e) {
      return [];
    }
  }

  async addRoot(name, path, category = "Custom") {
    try {
      const res = await fetch(`${this.apiBase}/roots`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ name, path, category })
      });
      return await res.json();
    } catch (e) {
      return null;
    }
  }

  async browse(path) {
    try {
      const res = await fetch(`${this.apiBase}/browse?path=${encodeURIComponent(path)}`);
      if (!res.ok) throw new Error('Browse failed');
      const data = await res.json();
      this.currentPath = path;
      return data.items || [];
    } catch (e) {
      console.error('Error browsing path:', e);
      return [];
    }
  }

  async search(query) {
    try {
      const res = await fetch(`${this.apiBase}/search?q=${encodeURIComponent(query)}`);
      const data = await res.json();
      return data.results || [];
    } catch (e) {
      return [];
    }
  }

  async getStatus() {
    try {
      const res = await fetch(`${this.apiBase}/workspace/status`);
      return await res.json();
    } catch (e) {
      return { scanning: false, pending: 0, indexed: 0 };
    }
  }
}
