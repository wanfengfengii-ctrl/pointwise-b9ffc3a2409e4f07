from dataclasses import dataclass
import sqlite3

from practice.samples import require_sample
from review.basis import save_confirmation_basis, save_primary_path
from review.qualification import qualify_sample


@dataclass(frozen=True)
class Confirmation:
    id: int
    sample_id: int
    state: str
    returned_by: int | None


def create_confirmation_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS confirmations (
            id INTEGER PRIMARY KEY,
            sample_id INTEGER NOT NULL REFERENCES samples(id),
            state TEXT NOT NULL,
            returned_by INTEGER REFERENCES observations(id),
            CHECK ((state = 'eligible' AND returned_by IS NULL)
                OR (state = 'returned' AND returned_by IS NOT NULL))
        )
    ''')
    db.execute('''
        CREATE UNIQUE INDEX IF NOT EXISTS one_current_confirmation
        ON confirmations(sample_id) WHERE state = 'eligible'
    ''')


def confirm_sample(db: sqlite3.Connection, class_id: int, sample_id: int) -> Confirmation:
    sample = require_sample(db, class_id, sample_id)
    current = get_current_confirmation(db, class_id, sample_id)
    if current is not None:
        return current
    qualification = qualify_sample(db, sample)
    if not qualification.qualifies:
        raise ValueError('样结仍待复核，当前观察未形成完整路径')
    cursor = db.execute('INSERT INTO confirmations(sample_id, state) VALUES (?, ?)',
                        (sample.id, 'eligible'))
    save_primary_path(db, cursor.lastrowid, qualification)
    save_confirmation_basis(db, cursor.lastrowid, qualification)
    return Confirmation(cursor.lastrowid, sample.id, 'eligible', None)


def get_current_confirmation(db: sqlite3.Connection, class_id: int,
                             sample_id: int) -> Confirmation | None:
    row = db.execute('''
        SELECT c.* FROM confirmations AS c JOIN samples AS s ON s.id = c.sample_id
        WHERE s.class_id = ? AND s.id = ? AND c.state = 'eligible'
    ''', (class_id, sample_id)).fetchone()
    return Confirmation(**dict(row)) if row is not None else None


def list_current_confirmations(db: sqlite3.Connection, class_id: int) -> tuple[Confirmation, ...]:
    rows = db.execute('''
        SELECT c.* FROM confirmations AS c JOIN samples AS s ON s.id = c.sample_id
        WHERE s.class_id = ? AND c.state = 'eligible' ORDER BY s.registration_order
    ''', (class_id,))
    return tuple(Confirmation(**dict(row)) for row in rows)


def return_confirmations(db: sqlite3.Connection, confirmations: tuple[int, ...],
                         observation_id: int) -> None:
    if not confirmations:
        return
    cursor = db.executemany('''
        UPDATE confirmations SET state = 'returned', returned_by = ?
        WHERE id = ? AND state = 'eligible'
    ''', ((observation_id, confirmation_id) for confirmation_id in confirmations))
    if cursor.rowcount != len(confirmations):
        raise sqlite3.IntegrityError('确认退回未完整写入')
