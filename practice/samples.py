from dataclasses import dataclass
import sqlite3


@dataclass(frozen=True)
class KnotSample:
    id: int
    class_id: int
    card_id: int
    practice_name: str
    knot_name: str
    registration_order: int


def create_sample_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS samples (
            id INTEGER PRIMARY KEY,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            card_id INTEGER NOT NULL REFERENCES cards(id),
            practice_name TEXT NOT NULL,
            knot_name TEXT NOT NULL,
            registration_order INTEGER NOT NULL CHECK (registration_order > 0),
            UNIQUE (class_id, registration_order)
        )
    ''')


def save_sample(db: sqlite3.Connection, class_id: int, card_id: int,
                practice_name: str, knot_name: str) -> KnotSample:
    row = db.execute('''
        INSERT INTO samples(class_id, card_id, practice_name, knot_name, registration_order)
        VALUES (?, ?, ?, ?, (
            SELECT COALESCE(MAX(registration_order), 0) + 1
            FROM samples WHERE class_id = ?
        ))
        RETURNING *
    ''', (class_id, card_id, practice_name, knot_name, class_id)).fetchone()
    return KnotSample(**dict(row))


def get_sample(db: sqlite3.Connection, class_id: int, sample_id: int) -> KnotSample | None:
    row = db.execute('SELECT * FROM samples WHERE class_id = ? AND id = ?',
                     (class_id, sample_id)).fetchone()
    return KnotSample(**dict(row)) if row is not None else None


def require_sample(db: sqlite3.Connection, class_id: int, sample_id: int) -> KnotSample:
    sample = get_sample(db, class_id, sample_id)
    if sample is None:
        raise LookupError(f'该班找不到样结 #{sample_id}')
    return sample


def list_samples(db: sqlite3.Connection, class_id: int) -> tuple[KnotSample, ...]:
    rows = db.execute('SELECT * FROM samples WHERE class_id = ? ORDER BY registration_order',
                      (class_id,))
    return tuple(KnotSample(**dict(row)) for row in rows)
