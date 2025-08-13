import os, datetime
from typing import Optional, Dict, Any
from pymongo import MongoClient, ReturnDocument

MONGO_URI = os.getenv("MONGODB_URI", "mongodb://localhost:27017")
DB_NAME = os.getenv("MONGODB_DB", "teammind_db")
COLL_NAME = os.getenv("MONGODB_COLL", "sessions")

_client = MongoClient(MONGO_URI)
_coll = _client[DB_NAME][COLL_NAME]


def save_state(session_id: str, state: Dict[str, Any]) -> None:
    doc = {
        "_id": session_id,
        "state": state,
        "updated_at": datetime.datetime.utcnow(),
    }
    _coll.replace_one({"_id": session_id}, doc, upsert=True)


def load_state(session_id: str) -> Optional[Dict[str, Any]]:
    doc = _coll.find_one({"_id": session_id})
    return doc["state"] if doc else None


def upsert_state(session_id: str, patch: Dict[str, Any]) -> Dict[str, Any]:
    return (
        _coll.find_one_and_update(
            {"_id": session_id},
            {
                "$set": {
                    **{f"state.{k}": v for k, v in patch.items()},
                    "updated_at": datetime.datetime.utcnow(),
                }
            },
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        or {}
    )
