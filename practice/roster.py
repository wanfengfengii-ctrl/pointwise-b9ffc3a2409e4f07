from dataclasses import dataclass
import sqlite3


@dataclass(frozen=True)
class ClassSession:
    id: int
    name: str


def create_roster_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL
        )
    ''')


def open_class(db: sqlite3.Connection, name: str) -> ClassSession:
    name = name.strip()
    if not 1 <= len(name) <= 120:
        raise ValueError('班名须填写 1 至 120 字')
    cursor = db.execute('INSERT INTO classes(name) VALUES (?)', (name,))
    return ClassSession(cursor.lastrowid, name)


def get_class(db: sqlite3.Connection, class_id: int) -> ClassSession | None:
    row = db.execute('SELECT id, name FROM classes WHERE id = ?', (class_id,)).fetchone()
    return ClassSession(**dict(row)) if row is not None else None


def require_class(db: sqlite3.Connection, class_id: int) -> ClassSession:
    session = get_class(db, class_id)
    if session is None:
        raise LookupError(f'找不到班次 #{class_id}')
    return session


def list_classes(db: sqlite3.Connection) -> tuple[ClassSession, ...]:
    return tuple(ClassSession(**dict(row))
                 for row in db.execute('SELECT id, name FROM classes ORDER BY id'))
