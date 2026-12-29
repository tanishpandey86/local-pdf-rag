"""Process-local FTS5 index, rebuilt lazily after mutations or restart."""

import sqlite3
from threading import RLock

lock = RLock()
_db = None


def invalidate():
    global _db
    with lock:
        if _db is not None:
            _db.close()
            _db = None


def keyword_hits(collection, terms, doc_id, limit):
    global _db
    if not terms:
        return []
    with lock:
        if _db is None:
            db = sqlite3.connect(":memory:", check_same_thread=False)
            db.execute(
                "CREATE VIRTUAL TABLE passages USING fts5(cid UNINDEXED, doc UNINDEXED, body)"
            )
            for offset in range(0, collection.count(), 500):
                batch = collection.get(
                    limit=500, offset=offset, include=["documents", "metadatas"]
                )
                db.executemany(
                    "INSERT INTO passages VALUES (?,?,?)",
                    (
                        (cid, m["doc_id"], text)
                        for cid, m, text in zip(
                            batch["ids"], batch["metadatas"], batch["documents"]
                        )
                    ),
                )
            _db = db
        query = " OR ".join(f'"{term}"' for term in terms)
        rows = _db.execute(
            "SELECT cid FROM passages WHERE passages MATCH ? AND (? IS NULL OR doc=?) ORDER BY rank, cid LIMIT ?",
            (query, doc_id, doc_id, limit),
        )
        return [row[0] for row in rows]
