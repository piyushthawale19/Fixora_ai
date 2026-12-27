from copy import deepcopy
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional
import uuid

from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import PyMongoError

from app.core.config import get_settings


class _InsertResult:
    def __init__(self, inserted_id: str) -> None:
        self.inserted_id = inserted_id


class _DeleteResult:
    def __init__(self, deleted_count: int) -> None:
        self.deleted_count = deleted_count


class _InMemoryCursor:
    def __init__(self, docs: List[Dict[str, Any]]) -> None:
        self._docs = docs

    def sort(self, key: str, direction: int = DESCENDING) -> "_InMemoryCursor":
        reverse = direction == DESCENDING
        self._docs.sort(key=lambda d: str(d.get(key, "")), reverse=reverse)
        return self

    def limit(self, count: int) -> "_InMemoryCursor":
        self._docs = self._docs[:count]
        return self

    def __iter__(self):
        return iter(self._docs)


class InMemoryMongoCollection:
    """Offline-compatible fallback mirroring PyMongo collection API for tests when mongod is stopped."""

    def __init__(self, name: str) -> None:
        self.name = name
        self._docs: List[Dict[str, Any]] = []

    @staticmethod
    def _matches(doc: Dict[str, Any], query: Optional[Dict[str, Any]]) -> bool:
        if not query:
            return True
        for key, expected in query.items():
            parts = key.split(".")
            cur: Any = doc
            for p in parts:
                if isinstance(cur, dict) and p in cur:
                    cur = cur[p]
                else:
                    cur = None
                    break
            if isinstance(expected, dict):
                if "$in" in expected and cur not in expected["$in"]:
                    return False
                if "$ne" in expected and cur == expected["$ne"]:
                    return False
            elif cur != expected:
                return False
        return True

    def insert_one(self, document: Dict[str, Any]) -> _InsertResult:
        doc = deepcopy(document)
        doc_id = str(doc.get("_id") or uuid.uuid4().hex)
        doc["_id"] = doc_id
        self._docs.append(doc)
        return _InsertResult(doc_id)

    def find_one(
        self,
        query: Optional[Dict[str, Any]] = None,
        sort: Optional[List[tuple[str, int]]] = None,
    ) -> Optional[Dict[str, Any]]:
        matches = [deepcopy(d) for d in self._docs if self._matches(d, query)]
        if sort:
            for field, direction in reversed(sort):
                matches.sort(key=lambda d: str(d.get(field, "")), reverse=(direction == DESCENDING))
        return matches[0] if matches else None

    def find(self, query: Optional[Dict[str, Any]] = None) -> _InMemoryCursor:
        matches = [deepcopy(d) for d in self._docs if self._matches(d, query)]
        return _InMemoryCursor(matches)

    def count_documents(self, query: Optional[Dict[str, Any]] = None) -> int:
        return sum(1 for d in self._docs if self._matches(d, query))

    def delete_many(self, query: Optional[Dict[str, Any]] = None) -> _DeleteResult:
        before = len(self._docs)
        self._docs = [d for d in self._docs if not self._matches(d, query)]
        return _DeleteResult(before - len(self._docs))

    def create_index(self, *_args, **_kwargs) -> None:
        return None


class MongoStore:
    """Manages MongoDB collections: call_transcripts, extracted_customer_details, agent_decision_logs."""

    def __init__(self) -> None:
        self._client: Optional[MongoClient] = None
        self._db = None
        self._mode: str = "uninitialized"
        self._memory_collections: Dict[str, InMemoryMongoCollection] = {
            "call_transcripts": InMemoryMongoCollection("call_transcripts"),
            "extracted_customer_details": InMemoryMongoCollection("extracted_customer_details"),
            "agent_decision_logs": InMemoryMongoCollection("agent_decision_logs"),
        }

    def connect(self) -> str:
        settings = get_settings()
        try:
            client = MongoClient(settings.MONGODB_URI, serverSelectionTimeoutMS=1500)
            client.admin.command("ping")
            self._client = client
            self._db = client[settings.MONGODB_DB_NAME]
            self._mode = "mongodb"
            self._ensure_indexes()
        except PyMongoError:
            if not settings.ALLOW_MEMORY_MONGO_FALLBACK:
                raise
            self._client = None
            self._db = None
            self._mode = "memory_fallback"
        return self._mode

    def _ensure_indexes(self) -> None:
        if self._db is None:
            return
        self._db["call_transcripts"].create_index([("visit_id", ASCENDING), ("created_at", DESCENDING)])
        self._db["extracted_customer_details"].create_index([("visit_id", ASCENDING), ("created_at", DESCENDING)])
        self._db["agent_decision_logs"].create_index([("human_handoff_required", ASCENDING), ("created_at", DESCENDING)])
        self._db["agent_decision_logs"].create_index([("visit_id", ASCENDING), ("created_at", DESCENDING)])

    @property
    def mode(self) -> str:
        if self._mode == "uninitialized":
            self.connect()
        return self._mode

    def collection(self, name: str):
        if self._mode == "uninitialized":
            self.connect()
        if self._db is not None:
            return self._db[name]
        return self._memory_collections[name]

    @property
    def call_transcripts(self):
        return self.collection("call_transcripts")

    @property
    def extracted_customer_details(self):
        return self.collection("extracted_customer_details")

    @property
    def agent_decision_logs(self):
        return self.collection("agent_decision_logs")

    def reset_all(self) -> None:
        for name in ("call_transcripts", "extracted_customer_details", "agent_decision_logs"):
            self.collection(name).delete_many({})

    def find_by_id(self, collection_name: str, doc_id: Optional[str]) -> Optional[Dict[str, Any]]:
        if not doc_id:
            return None
        col = self.collection(collection_name)
        if self._db is not None:
            try:
                from bson import ObjectId

                return col.find_one({"_id": ObjectId(doc_id)})
            except Exception:
                return col.find_one({"_id": doc_id})
        return col.find_one({"_id": doc_id})


mongo_store = MongoStore()


def serialize_mongo_doc(doc: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    if doc is None:
        return None
    out = dict(doc)
    if "_id" in out:
        out["_id"] = str(out["_id"])
    for k, v in list(out.items()):
        if isinstance(v, datetime):
            out[k] = v.astimezone(timezone.utc).isoformat()
    return out

