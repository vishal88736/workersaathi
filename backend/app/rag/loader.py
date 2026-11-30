"""
loader.py -- Loads the research package into RAGDocument objects.

Reads knowledge_items.json, source_registry.json, gaps.json, conflicts.json
from the workersaathi research package and normalizes them into
RAGDocument objects ready for chunking and embedding.
"""

import json
from pathlib import Path
from collections import Counter
from typing import Optional

from app.rag.models import (
    RAGDocument, EvidenceLevel, SOURCE_TYPE_TO_EVIDENCE,
)
from app.rag.state_knowledge import load_state_knowledge


class ResearchLoader:
    """
    Loads the WorkerSaathi research package.

    Input:  knowledge/workersaathi/json/
    Output: list[RAGDocument], gaps, conflicts
    """

    def __init__(self, data_dir: str):
        self._dir = Path(data_dir)
        self._knowledge_items = []
        self._source_registry = {}
        self._gaps = []
        self._conflicts = []

    def load(self):
        """Load all JSON files from the research package."""
        # Knowledge items
        ki_path = self._dir / "knowledge_items.json"
        if ki_path.exists():
            with open(ki_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._knowledge_items = data.get("items", [])

        state_pack = load_state_knowledge(self._dir)
        replaced = set(state_pack["replaces"])
        self._knowledge_items = [
            item for item in self._knowledge_items if item.get("source_id") not in replaced
        ] + state_pack["items"]

        # Source registry
        sr_path = self._dir / "source_registry.json"
        if sr_path.exists():
            with open(sr_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            for src in data.get("sources", []):
                self._source_registry[src["source_id"]] = src
        for item in state_pack["items"]:
            self._source_registry[item["source_id"]] = {
                "source_id": item["source_id"],
                "title": item["title"],
                "url": item["official_url"],
                "source_type": item["source_type"],
                "jurisdiction": item["jurisdiction"],
                "state": item["state"],
                "status": item["legal_status"],
            }

        # Gaps
        gaps_path = self._dir / "gaps.json"
        if gaps_path.exists():
            with open(gaps_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._gaps = data.get("gaps", [])

        # Conflicts
        conflicts_path = self._dir / "conflicts.json"
        if conflicts_path.exists():
            with open(conflicts_path, "r", encoding="utf-8") as f:
                data = json.load(f)
            self._conflicts = data.get("conflicts", [])

        print(f"  Loaded: {len(self._knowledge_items)} knowledge items, "
              f"{len(self._source_registry)} sources, "
              f"{len(self._gaps)} gaps, {len(self._conflicts)} conflicts")

    def to_rag_documents(self) -> list[RAGDocument]:
        """Convert knowledge items to RAGDocument objects."""
        docs = []

        ids = Counter(item.get("source_id", "") for item in self._knowledge_items)
        for item in self._knowledge_items:
            content = item.get("content", "").strip()
            if not content:
                fields = {
                    "eligibility": "Eligibility",
                    "procedure": "Procedure",
                    "benefit": "Benefit",
                    "authority_responsible": "Responsible authority",
                    "limitations": "Limitations",
                    "documents_required": "Documents required",
                    "notes": "Notes",
                }
                parts = []
                for field, label in fields.items():
                    value = item.get(field)
                    if isinstance(value, list):
                        value = ", ".join(value)
                    if value:
                        parts.append(f"{label}: {value}")
                if not parts:
                    continue
                content = "\n".join([item.get("title", ""), *parts])
            source_id = item.get("source_id", "")
            doc_id = source_id
            if ids[source_id] > 1:
                doc_id = f"{source_id}:{item.get('section') or 'overview'}"

            # Determine evidence level from source_type
            source_type = item.get("source_type", "other")
            evidence_level = SOURCE_TYPE_TO_EVIDENCE.get(
                source_type, EvidenceLevel.SECONDARY
            ).value

            doc = RAGDocument(
                doc_id=doc_id,
                text=content,
                source_id=item.get("source_id", ""),
                title=item.get("title", ""),
                authority=item.get("authority", ""),
                jurisdiction=item.get("jurisdiction", "central"),
                state=item.get("state", ""),
                source_type=source_type,
                evidence_level=evidence_level,
                worker_types=item.get("worker_types", ["all_workers"]),
                issue_categories=item.get("issue_categories", ["all"]),
                topic=item.get("topic", ""),
                chapter=item.get("chapter", ""),
                section=item.get("section", ""),
                subsection=item.get("subsection", ""),
                legal_status=item.get("legal_status", ""),
                effective_from=item.get("effective_from", ""),
                official_url=item.get("official_url", ""),
                document_url=item.get("document_url", ""),
                last_verified=item.get("last_verified", ""),
                notes=item.get("notes", ""),
            )
            docs.append(doc)

        print(f"  Created {len(docs)} RAG documents")
        return docs

    @property
    def gaps(self) -> list[dict]:
        return self._gaps

    @property
    def conflicts(self) -> list[dict]:
        return self._conflicts

    @property
    def source_registry(self) -> dict:
        return self._source_registry
