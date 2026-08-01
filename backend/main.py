"""
AION Workspace Backend - FastAPI REST API Application
Implements root sandboxing, SQLite indexing, Workspace API, and Agent Query routes.
"""

import os
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query, Body, Response
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import Optional, List, Dict, Any

from backend.config import config_manager
from backend.filesystem import fs_sandbox
from backend.workspace_api import workspace_api
from backend.scanner import workspace_scanner
from backend.watcher import workspace_watcher
from backend.agent.provider import agent_provider_instance

app = FastAPI(title="AION Workspace API", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Startup / Shutdown Hooks
@app.on_event("startup")
def startup_event():
    import threading
    # Initial scan in background thread so server starts instantly
    threading.Thread(target=workspace_scanner.full_scan, daemon=True).start()
    workspace_watcher.start()

@app.on_event("shutdown")
def shutdown_event():
    workspace_watcher.stop()

# ----------------- ROOTS & CATEGORIES REST ROUTES ----------------- #

@app.get("/api/roots")
def get_roots():
    return {"roots": config_manager.get_roots()}

@app.get("/api/roots/suggestions")
def get_root_suggestions():
    return {"suggestions": config_manager.detect_os_suggestions()}

class AddRootRequest(BaseModel):
    name: str
    path: str
    category: str = "Custom"

@app.post("/api/roots")
def add_root(req: AddRootRequest):
    try:
        root_obj = config_manager.add_root(req.name, req.path, req.category)
        workspace_scanner.scan_root(root_obj)
        workspace_watcher.start()
        return {"status": "success", "root": root_obj}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

# ----------------- FILESYSTEM SANDBOX REST ROUTES ----------------- #

@app.get("/api/browse")
def browse_path(path: str):
    try:
        items = fs_sandbox.list_directory(path)
        return {"path": path, "items": items}
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))
    except FileNotFoundError as fnf:
        raise HTTPException(status_code=404, detail=str(fnf))

@app.get("/api/file/read")
def read_file(path: str):
    try:
        file_bytes = fs_sandbox.read_file_bytes(path)
        ext = Path(path).suffix.lower()
        media_type = "application/pdf" if ext == ".pdf" else "application/octet-stream"
        return Response(content=file_bytes, media_type=media_type)
    except PermissionError as pe:
        raise HTTPException(status_code=403, detail=str(pe))

class SaveFileRequest(BaseModel):
    path: str
    content_base64: Optional[str] = None

@app.post("/api/file/save")
def save_file(req: SaveFileRequest):
    import base64
    try:
        pdf_bytes = base64.b64decode(req.content_base64) if req.content_base64 else b""
        saved = workspace_api.save_generated_document(
            target_folder_path=str(Path(req.path).parent),
            filename=Path(req.path).name,
            pdf_bytes=pdf_bytes
        )
        return {"status": "success", "saved": saved}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

# ----------------- WORKSPACE API & SEARCH REST ROUTES ----------------- #

@app.get("/api/workspace/status")
def get_workspace_status():
    return workspace_api.get_status()

@app.post("/api/workspace/refresh")
def refresh_workspace():
    res = workspace_api.scan_workspace()
    return {"status": "success", "res": res}

@app.get("/api/documents/{document_id}")
def get_document_details(document_id: str):
    doc = workspace_api.get_document(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc

@app.get("/api/search")
def search_workspace(q: str = Query(..., min_length=1), top_k: int = 8, document_id: Optional[str] = None):
    results = workspace_api.search(q, top_k=top_k, document_id=document_id)
    return {"query": q, "results": results}

# ----------------- AGENT QUERY REST ROUTE ----------------- #

class AgentQueryRequest(BaseModel):
    message: str
    document_id: Optional[str] = None
    action: str = "chat"

@app.post("/api/agent/query")
def agent_query(req: AgentQueryRequest):
    # 1. Vector RAG search for relevant paragraphs
    hits = workspace_api.search(req.message, top_k=5, document_id=req.document_id)
    # 2. Execute grounded reasoning
    res = agent_provider_instance.complete(req.message, hits, action=req.action)
    return res

# ----------------- MOUNT FRONTEND STATIC FILES ----------------- #

FRONTEND_DIR = Path(__file__).parent.parent / "frontend"
if not FRONTEND_DIR.exists():
    FRONTEND_DIR = Path(__file__).parent.parent  # Root directory fallback

app.mount("/", StaticFiles(directory=str(FRONTEND_DIR.resolve()), html=True), name="frontend")
