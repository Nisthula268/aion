"""
Structure Extractor
Classifies spans into headings and groups lines into structured paragraphs with bounding positions.
"""

import json
from typing import List, Dict, Any

class StructureExtractor:
    @staticmethod
    def segment_paragraphs(page_dict: dict, page_num: int) -> List[Dict[str, Any]]:
        """Segment raw fitz page text dict into structured paragraphs."""
        paragraphs = []
        blocks = page_dict.get("blocks", [])

        current_heading = f"Page {page_num}"
        seq = 1

        for b in blocks:
            if b.get("type") == 0:  # Text block
                lines_text = []
                bbox = b.get("bbox", [0, 0, 0, 0])

                for l in b.get("lines", []):
                    line_str = "".join([s.get("text", "") for s in l.get("spans", [])]).strip()
                    if line_str:
                        lines_text.append(line_str)

                full_block_text = " ".join(lines_text).strip()
                if not full_block_text:
                    continue

                # Heading heuristic: short text (<60 chars), bold or uppercase
                if len(full_block_text) < 60 and (full_block_text.isupper() or full_block_text.startswith("Section") or full_block_text.startswith("Chapter") or full_block_text.endswith(":")):
                    current_heading = full_block_text
                    continue

                paragraphs.append({
                    "heading": current_heading,
                    "text": full_block_text,
                    "position_json": json.dumps({
                        "x": bbox[0], "y": bbox[1],
                        "width": bbox[2] - bbox[0], "height": bbox[3] - bbox[1]
                    }),
                    "seq": seq
                })
                seq += 1

        return paragraphs

structure_extractor = StructureExtractor()
