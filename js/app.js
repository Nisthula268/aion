/**
 * AION Workspace Main Controller (v2.0 Backend Synchronized)
 * Orchestrates Explorer, PDF Viewer, SQLite Indexing status, Semantic Search, and Qwen Agent.
 */

import { FileSystemManager } from './fs-access.js';
import { PDFHandler } from './pdf-handler.js';
import { PDFGenerator } from './pdf-generator.js';

class AionApp {
  constructor() {
    this.fsManager = new FileSystemManager();
    this.pdfHandler = new PDFHandler();

    this.currentViewMode = 'pdf';
    this.activeDocument = null;
    this.currentScale = 1.25;
    this.currentFolderPath = null;
    this.lastAgentResult = null;

    this.initUI();
    this.bindEvents();
    this.startStatusPolling();
    this.loadSuggestions();
  }

  async initUI() {
    const badge = document.getElementById('fsSupportBadge');
    if (badge) {
      badge.textContent = 'AION Core v2.0 Active';
      badge.className = 'logo-badge';
    }
  }

  startStatusPolling() {
    setInterval(async () => {
      const status = await this.fsManager.getStatus();
      const badge = document.getElementById('fsSupportBadge');
      if (badge && status) {
        if (status.scanning || status.pending > 0) {
          badge.textContent = `Indexing (${status.pending} files...)`;
          badge.style.color = '#f59e0b';
        } else {
          badge.textContent = `AION Core • ${status.indexed} Files Indexed`;
          badge.style.color = '#10b981';
        }
      }
    }, 2500);
  }

  async loadSuggestions() {
    const suggestions = await this.fsManager.getRootSuggestions();
    const roots = await this.fsManager.getRoots();

    const suggestContainer = document.getElementById('suggestionChips');
    if (suggestContainer) {
      suggestContainer.innerHTML = suggestions.map(s => `
        <button class="tool-chip ${s.is_added ? 'active' : ''}" data-path="${s.path}" data-label="${s.label}" data-cat="${s.category}">
          <i class="fa-solid ${s.is_added ? 'fa-check' : 'fa-plus'}"></i> ${s.label}
        </button>
      `).join('');

      suggestContainer.querySelectorAll('.tool-chip').forEach(chip => {
        chip.addEventListener('click', async () => {
          const path = chip.dataset.path;
          const label = chip.dataset.label;
          const cat = chip.dataset.cat;
          await this.fsManager.addRoot(label, path, cat);
          this.loadSuggestions();
          const items = await this.fsManager.browse(path);
          this.renderFolderGrid(items, `${label} Folder`, path);
        });
      });
    }

    if (roots.length > 0) {
      const items = await this.fsManager.browse(roots[0].path);
      this.renderFolderGrid(items, `${roots[0].name} Folder`, roots[0].path);
    }
  }

  bindEvents() {
    // 1. Search Bar Semantic RAG Integration
    const searchInput = document.getElementById('headerSearchInput');
    if (searchInput) {
      let timeout = null;
      searchInput.addEventListener('input', (e) => {
        clearTimeout(timeout);
        const query = e.target.value.trim();
        if (query.length > 2) {
          timeout = setTimeout(() => this.performSearch(query), 300);
        }
      });
    }

    // 2. Navigation Items
    document.querySelectorAll('.nav-item').forEach(item => {
      item.addEventListener('click', async () => {
        document.querySelectorAll('.nav-item').forEach(i => i.classList.remove('active'));
        item.classList.add('active');
        const cat = item.dataset.category;
        const roots = await this.fsManager.getRoots();
        const matched = roots.find(r => r.category === cat || r.name === cat);
        if (matched) {
          const items = await this.fsManager.browse(matched.path);
          this.renderFolderGrid(items, `${matched.name} Folder`, matched.path);
          this.switchViewMode('folder');
        }
      });
    });

    // 3. View Mode Tabs
    document.querySelectorAll('.tab-btn').forEach(btn => {
      btn.addEventListener('click', () => {
        const view = btn.dataset.view;
        this.switchViewMode(view);
      });
    });

    // 4. Zoom & Page Navigation Controls
    document.getElementById('btnZoomIn')?.addEventListener('click', () => {
      this.currentScale += 0.15;
      this.renderCurrentPDFPage();
    });
    document.getElementById('btnZoomOut')?.addEventListener('click', () => {
      if (this.currentScale > 0.5) {
        this.currentScale -= 0.15;
        this.renderCurrentPDFPage();
      }
    });

    document.getElementById('btnPrevPage')?.addEventListener('click', () => {
      if (this.pdfHandler.currentPageNum > 1) {
        this.pdfHandler.currentPageNum--;
        this.renderCurrentPDFPage();
      }
    });
    document.getElementById('btnNextPage')?.addEventListener('click', () => {
      if (this.pdfHandler.currentPageNum < this.pdfHandler.totalPageCount) {
        this.pdfHandler.currentPageNum++;
        this.renderCurrentPDFPage();
      }
    });

    // 5. Agent Quick Tool Chips
    document.querySelectorAll('.tool-chip[data-action]').forEach(chip => {
      chip.addEventListener('click', () => {
        const action = chip.dataset.action;
        this.triggerAgentAction(action);
      });
    });

    // 6. Agent Send Form
    document.getElementById('agentSendForm')?.addEventListener('submit', (e) => {
      e.preventDefault();
      const input = document.getElementById('agentInput');
      const text = input.value.trim();
      if (text) {
        this.sendAgentUserMessage(text);
        input.value = '';
      }
    });
  }

  async performSearch(query) {
    const hits = await this.fsManager.search(query);
    if (hits.length > 0) {
      this.appendAgentChatMessage('agent', {
        title: `Search Hits for "${query}"`,
        markdown: hits.map(h => `- **${h.document_name}** (Page ${h.page}): ${h.text}`).join('\n')
      });
    }
  }

  renderFolderGrid(items, title = 'Folder Contents', folderPath = null) {
    const container = document.getElementById('folderGridContainer');
    if (!container) return;

    this.currentFolderPath = folderPath;

    document.getElementById('folderTitle').textContent = title;
    document.getElementById('folderMetaSub').textContent = `${items.length} items`;

    const backCard = folderPath ? `
      <div class="file-card folder-back-card" data-back="1">
        <div class="file-card-top">
          <div class="file-card-icon">
            <i class="fa-solid fa-arrow-left"></i>
          </div>
          <span class="file-type-badge">UP</span>
        </div>
        <div class="file-card-details">
          <h4>.. Back to Parent Folder</h4>
          <p>Navigate up one level</p>
        </div>
      </div>
    ` : '';

    container.innerHTML = backCard + items.map((file, idx) => `
      <div class="file-card ${file.is_dir ? 'folder-card' : ''}" data-path="${file.path}" data-is-dir="${file.is_dir}">
        <div class="file-card-top">
          <div class="file-card-icon">
            <i class="fa-solid ${file.is_dir ? 'fa-folder' : 'fa-file-pdf'}"></i>
          </div>
          <span class="file-type-badge">${file.is_dir ? 'DIR' : 'PDF'}</span>
        </div>
        <div class="file-card-details">
          <h4>${file.name}</h4>
          <p>${file.is_dir ? 'Directory' : `${(file.size_bytes / 1024).toFixed(1)} KB`}</p>
        </div>
        <div class="file-card-actions">
          <button class="btn-card-action btn-open-card" data-path="${file.path}" data-is-dir="${file.is_dir}">
            <i class="fa-solid fa-folder-open"></i> ${file.is_dir ? 'Open Folder' : 'Open'}
          </button>
        </div>
      </div>
    `).join('');

    container.querySelectorAll('.file-card').forEach(card => {
      card.addEventListener('click', (e) => {
        e.stopPropagation();
        if (card.dataset.back) {
          this.navigateUp();
        } else if (card.dataset.isDir === 'true') {
          this.openDirectory(card.dataset.path);
        } else {
          this.openDocumentPath(card.dataset.path);
        }
      });
    });
  }

  async openDirectory(path) {
    try {
      const items = await this.fsManager.browse(path);
      const name = path.split(/[\/\\]/).filter(Boolean).pop() || path;
      this.renderFolderGrid(items, `${name} Folder`, path);
    } catch (e) {
      this.showToast(`Failed to open folder: ${e.message || e}`, 'error');
    }
  }

  navigateUp() {
    const parts = (this.currentFolderPath || '').split(/[\/\\]/).filter(Boolean);
    if (parts.length <= 1) return;
    parts.pop();
    this.openDirectory(parts.join('/'));
  }

  async openDocumentPath(path) {
    this.activeDocument = { name: path.split(/[\/\\]/).pop(), path };
    document.getElementById('currentFilename').textContent = this.activeDocument.name;

    try {
      if (!window.pdfjsLib) {
        this.showToast('PDF.js failed to load — local library missing from js/libs/', 'error');
        return;
      }

      const fileUrl = `/api/file/read?path=${encodeURIComponent(path)}`;
      const res = await fetch(fileUrl);
      if (!res.ok) {
        const errBody = await res.json().catch(() => null);
        this.showToast(`Failed to load PDF (HTTP ${res.status}): ${errBody?.detail || res.statusText}`, 'error');
        return;
      }

      await this.pdfHandler.loadDocument(await res.arrayBuffer());
      await this.renderCurrentPDFPage();
      this.switchViewMode('pdf');
    } catch (e) {
      console.error('Failed to load document:', e);
      this.showToast(`Failed to open document: ${e.message || e}`, 'error');
    }
  }

  showToast(message, type = 'info') {
    let toast = document.getElementById('appToast');
    if (!toast) {
      toast = document.createElement('div');
      toast.id = 'appToast';
      toast.className = 'toast';
      document.body.appendChild(toast);
    }
    toast.textContent = message;
    toast.className = `toast toast-${type} show`;
    clearTimeout(this._toastTimer);
    this._toastTimer = setTimeout(() => toast.classList.remove('show'), 4000);
  }

  async renderCurrentPDFPage() {
    const canvas = document.getElementById('pdfCanvas');
    if (!canvas || !this.pdfHandler.pdfDoc) return;
    await this.pdfHandler.renderPage(this.pdfHandler.currentPageNum, canvas, this.currentScale);

    document.getElementById('pageInput').value = this.pdfHandler.currentPageNum;
    document.getElementById('totalPages').textContent = `/ ${this.pdfHandler.totalPageCount}`;
  }

  switchViewMode(mode) {
    this.currentViewMode = mode;
    document.querySelectorAll('.tab-btn').forEach(b => {
      b.classList.toggle('active', b.dataset.view === mode);
    });
    document.querySelectorAll('.view-section').forEach(sec => sec.classList.remove('active'));

    const targetId = { folder: 'viewFolder', pdf: 'viewPDF', text: 'viewText', tables: 'viewTables', images: 'viewImages', edit: 'viewEdit' }[mode];
    if (targetId) document.getElementById(targetId)?.classList.add('active');
  }

  async triggerAgentAction(action) {
    this.appendAgentChatMessage('user', { markdown: `Action: **${action.toUpperCase()}**` });
    const res = await fetch('/api/agent/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: action, action })
    });
    const data = await res.json();
    this.appendAgentChatMessage('agent', data);
  }

  async sendAgentUserMessage(text) {
    this.appendAgentChatMessage('user', { markdown: text });
    const res = await fetch('/api/agent/query', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: text, action: 'chat' })
    });
    const data = await res.json();
    this.appendAgentChatMessage('agent', data);
  }

  appendAgentChatMessage(sender, data) {
    const feed = document.getElementById('agentChatFeed');
    if (!feed) return;

    const isAgent = sender === 'agent';
    const msgDiv = document.createElement('div');
    msgDiv.className = `chat-message ${sender}`;

    const formattedBody = window.marked ? window.marked.parse(data.markdown || '') : data.markdown;

    msgDiv.innerHTML = `
      <div class="msg-header">
        <span>${isAgent ? '<i class="fa-solid fa-robot"></i> Qwen 2.5 (Local RAG)' : 'You'}</span>
      </div>
      <div class="msg-bubble">
        ${data.title ? `<strong style="display:block;margin-bottom:6px;color:var(--accent-primary);">${data.title}</strong>` : ''}
        ${formattedBody}
      </div>
    `;

    feed.appendChild(msgDiv);
    feed.scrollTop = feed.scrollHeight;
  }
}

document.addEventListener('DOMContentLoaded', () => {
  window.aionApp = new AionApp();
});
