import sqlite3

from review.qualification import Qualification


def create_basis_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS confirmation_primary_path (
            confirmation_id INTEGER PRIMARY KEY REFERENCES confirmations(id),
            path TEXT NOT NULL CHECK (path IN ('direct', 'steps'))
        )
    ''')


def save_primary_path(db: sqlite3.Connection, confirmation_id: int,
                      qualification: Qualification) -> None:
    path = 'direct' if qualification.direct else 'steps'
    db.execute('INSERT INTO confirmation_primary_path(confirmation_id, path) VALUES (?, ?)',
               (confirmation_id, path))


def load_primary_path(db: sqlite3.Connection, confirmation_id: int) -> str:
    row = db.execute('SELECT path FROM confirmation_primary_path WHERE confirmation_id = ?',
                     (confirmation_id,)).fetchone()
    if row is None:
        raise sqlite3.IntegrityError(f'找不到确认 #{confirmation_id} 的核验路径')
    return row['path']
