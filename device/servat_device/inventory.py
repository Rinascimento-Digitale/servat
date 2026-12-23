"""SQLite persistence and pluggable OpenAI-compatible VLM inventory analyzer."""

from __future__ import annotations

import base64
import json
import sqlite3
import time
import urllib.request
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional


@dataclass
class InventoryItem:
    name: str
    quantity: int = 1
    category: str = "other"
    updated_at: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "quantity": self.quantity,
            "category": self.category,
            "updated_at": self.updated_at,
        }


@dataclass
class VisionAnalysis:
    items: Optional[List[InventoryItem]] = None
    added: List[str] = field(default_factory=list)
    removed: List[str] = field(default_factory=list)
    summary: str = ""


class VisionAnalyzer(ABC):
    """Pluggable vision backend to turn fridge keyframes into inventory updates."""

    @abstractmethod
    def analyze(
        self,
        keyframes_jpeg: List[bytes],
        current_inventory: List[InventoryItem],
    ) -> VisionAnalysis:
        """Analyze entry/exit keyframes + final snapshot against current inventory."""


class NoopAnalyzer(VisionAnalyzer):
    """Default privacy-first analyzer: keeps snapshots without calling any AI model."""

    def analyze(
        self,
        keyframes_jpeg: List[bytes],
        current_inventory: List[InventoryItem],
    ) -> VisionAnalysis:
        return VisionAnalysis(items=None, summary="Snapshot captured (vision AI disabled)")


class OpenAICompatibleVLMAnalyzer(VisionAnalyzer):
    """Calls any OpenAI-compatible /v1/chat/completions endpoint (Ollama, llama.cpp, OpenAI)."""

    SYSTEM_PROMPT = (
        "You analyze refrigerator camera keyframes (captured while the door opened and "
        "just before closing). Return strict JSON with keys: "
        '{"items": [{"name": str, "quantity": int, "category": str}], '
        '"added": [str], "removed": [str], "summary": str}. '
        "Keep item names concise and lowercase."
    )

    def __init__(
        self,
        endpoint: str,
        model: str,
        api_key: str = "",
        timeout_sec: float = 30.0,
    ) -> None:
        self.endpoint = endpoint.rstrip("/")
        self.model = model
        self.api_key = api_key
        self.timeout_sec = timeout_sec

    def analyze(
        self,
        keyframes_jpeg: List[bytes],
        current_inventory: List[InventoryItem],
    ) -> VisionAnalysis:
        if not keyframes_jpeg:
            return VisionAnalysis(summary="No frames provided")

        inv_text = json.dumps([i.to_dict() for i in current_inventory])
        user_content: List[Dict[str, Any]] = [
            {
                "type": "text",
                "text": (
                    f"Previous inventory: {inv_text}. "
                    "Inspect the following refrigerator keyframes (chronological order, "
                    "last image is final shelf state) and return the updated JSON."
                ),
            }
        ]
        # Cap at 4 representative frames to stay fast on local VLMs
        selected = keyframes_jpeg[-4:]
        for raw in selected:
            b64 = base64.b64encode(raw).decode("ascii")
            user_content.append(
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{b64}"},
                }
            )

        payload = {
            "model": self.model,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_content},
            ],
        }
        url = (
            self.endpoint
            if self.endpoint.endswith("/chat/completions")
            else f"{self.endpoint}/v1/chat/completions"
        )
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers=headers,
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=self.timeout_sec) as resp:
            body = json.loads(resp.read().decode("utf-8"))

        content = body["choices"][0]["message"]["content"]
        parsed = json.loads(content)
        now = time.time()
        items = [
            InventoryItem(
                name=str(it["name"]).strip().lower(),
                quantity=max(1, int(it.get("quantity", 1))),
                category=str(it.get("category", "other")).strip().lower(),
                updated_at=now,
            )
            for it in parsed.get("items", [])
            if str(it.get("name", "")).strip()
        ]
        return VisionAnalysis(
            items=items,
            added=[str(x) for x in parsed.get("added", [])],
            removed=[str(x) for x in parsed.get("removed", [])],
            summary=str(parsed.get("summary", "")),
        )


class InventoryStore:
    """SQLite-backed local storage for fridge inventory and door capture events."""

    def __init__(self, data_dir: Path, max_events: int = 100) -> None:
        self.data_dir = Path(data_dir)
        self.snapshots_dir = self.data_dir / "snapshots"
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        self.db_path = self.data_dir / "servat.db"
        self.max_events = max_events
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS inventory_items (
                    name TEXT PRIMARY KEY,
                    quantity INTEGER NOT NULL DEFAULT 1,
                    category TEXT NOT NULL DEFAULT 'other',
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS door_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    opened_at REAL NOT NULL,
                    closed_at REAL NOT NULL,
                    frame_count INTEGER NOT NULL,
                    snapshot_file TEXT NOT NULL,
                    added_json TEXT NOT NULL DEFAULT '[]',
                    removed_json TEXT NOT NULL DEFAULT '[]',
                    summary TEXT NOT NULL DEFAULT ''
                );
                """
            )

    def save_snapshot(self, jpeg_bytes: bytes, timestamp: Optional[float] = None) -> str:
        ts = timestamp or time.time()
        filename = f"snap_{int(ts * 1000)}.jpg"
        (self.snapshots_dir / filename).write_bytes(jpeg_bytes)
        (self.snapshots_dir / "latest.jpg").write_bytes(jpeg_bytes)
        return filename

    def get_latest_snapshot(self) -> Optional[bytes]:
        latest = self.snapshots_dir / "latest.jpg"
        if latest.exists():
            return latest.read_bytes()
        return None

    def record_event(
        self,
        opened_at: float,
        closed_at: float,
        frame_count: int,
        snapshot_file: str,
        analysis: Optional[VisionAnalysis] = None,
    ) -> int:
        added = analysis.added if analysis else []
        removed = analysis.removed if analysis else []
        summary = analysis.summary if analysis else ""
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO door_events
                    (opened_at, closed_at, frame_count, snapshot_file, added_json, removed_json, summary)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    opened_at,
                    closed_at,
                    frame_count,
                    snapshot_file,
                    json.dumps(added),
                    json.dumps(removed),
                    summary,
                ),
            )
            event_id = int(cur.lastrowid)
            if analysis and analysis.items is not None:
                conn.execute("DELETE FROM inventory_items")
                for item in analysis.items:
                    conn.execute(
                        """
                        INSERT INTO inventory_items (name, quantity, category, updated_at)
                        VALUES (?, ?, ?, ?)
                        """,
                        (item.name, item.quantity, item.category, item.updated_at),
                    )
            self._prune_old_events(conn)
        return event_id

    def _prune_old_events(self, conn: sqlite3.Connection) -> None:
        rows = conn.execute(
            "SELECT id, snapshot_file FROM door_events ORDER BY id DESC LIMIT -1 OFFSET ?",
            (self.max_events,),
        ).fetchall()
        for row in rows:
            snap = self.snapshots_dir / row["snapshot_file"]
            if snap.exists():
                snap.unlink(missing_ok=True)
            conn.execute("DELETE FROM door_events WHERE id = ?", (row["id"],))

    def list_items(self) -> List[InventoryItem]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT name, quantity, category, updated_at FROM inventory_items ORDER BY name ASC"
            ).fetchall()
        return [
            InventoryItem(
                name=r["name"],
                quantity=int(r["quantity"]),
                category=r["category"],
                updated_at=float(r["updated_at"]),
            )
            for r in rows
        ]

    def replace_items(self, items: List[InventoryItem]) -> None:
        now = time.time()
        with self._connect() as conn:
            conn.execute("DELETE FROM inventory_items")
            for item in items:
                name = item.name.strip().lower()
                if not name:
                    continue
                conn.execute(
                    """
                    INSERT OR REPLACE INTO inventory_items (name, quantity, category, updated_at)
                    VALUES (?, ?, ?, ?)
                    """,
                    (name, max(1, int(item.quantity)), item.category.strip().lower() or "other", now),
                )

    def list_events(self, limit: int = 20) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT id, opened_at, closed_at, frame_count, snapshot_file,
                       added_json, removed_json, summary
                FROM door_events
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "opened_at": float(r["opened_at"]),
                "closed_at": float(r["closed_at"]),
                "frame_count": int(r["frame_count"]),
                "snapshot_file": r["snapshot_file"],
                "added": json.loads(r["added_json"]),
                "removed": json.loads(r["removed_json"]),
                "summary": r["summary"],
            }
            for r in rows
        ]
