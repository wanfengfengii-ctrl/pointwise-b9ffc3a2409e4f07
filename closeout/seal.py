from dataclasses import dataclass
import sqlite3

from closeout.eligibility import list_eligible_samples
from closeout.summary import build_summary, encode_summary
from practice.roster import require_class


@dataclass(frozen=True)
class SealedEdition:
    id: int
    class_id: int
    format_version: int
    snapshot: str


def create_edition_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS editions (
            id INTEGER PRIMARY KEY,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            format_version INTEGER NOT NULL CHECK (format_version IN (1, 2)),
            snapshot TEXT NOT NULL
        )
    ''')


def seal_class(db: sqlite3.Connection, class_id: int) -> SealedEdition:
    session = require_class(db, class_id)
    rows = build_summary(list_eligible_samples(db, session.id))
    snapshot = encode_summary(session.id, session.name, rows)
    cursor = db.execute('INSERT INTO editions(class_id, format_version, snapshot) VALUES (?, 2, ?)',
                        (session.id, snapshot))
    return SealedEdition(cursor.lastrowid, session.id, 2, snapshot)


def load_edition_snapshot(db: sqlite3.Connection, edition_id: int) -> SealedEdition | None:
    row = db.execute('SELECT * FROM editions WHERE id = ?', (edition_id,)).fetchone()
    return SealedEdition(**dict(row)) if row is not None else None
