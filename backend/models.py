"""
AION Workspace Data Models
Pydantic schemas and dataclasses for Workspace DB.
"""

from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

class RootModel(BaseModel):
    id: str
    name: str
    path: str
    category: str = "Custom"

class DocumentModel(BaseModel):
    id: str
    root_id: str
    path: str
    name: str
    ext: str
    size_bytes: int = 0
    modified_at: float = 0.0
    indexed_at: Optional[float] = None
    page_count: int = 0
    status: str = "pending"  # pending | processing | indexed | error
    error: Optional[str] = None

class PageModel(BaseModel):
    id: str
    document_id: str
    page_number: int
    width: float = 0.0
    height: float = 0.0
    has_text_layer: int = 1

class ParagraphModel(BaseModel):
    id: str
    document_id: str
    page_id: str
    page_number: int
    heading: Optional[str] = None
    text: str
    keywords: Optional[str] = None
    position_json: Optional[str] = None
    seq: int = 0

class TableExtractedModel(BaseModel):
    id: str
    document_id: str
    page_number: int
    headers_json: str
    rows_json: str

class ImageExtractedModel(BaseModel):
    id: str
    document_id: str
    page_number: int
    name: str
    width: int = 0
    height: int = 0
    cache_path: str

class SearchHit(BaseModel):
    paragraph_id: str
    document_id: str
    document_name: str
    page: int
    heading: Optional[str] = None
    text: str
    score: float
