from collections.abc import Iterable
from dataclasses import dataclass
import sqlite3


@dataclass(frozen=True)
class PreviewContext:
    id: int
    class_id: int
    observation_id: int
    impact_count: int
    confirmation_ids: frozenset[int] = frozenset()


def create_preview_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS withdrawal_previews (
            id INTEGER PRIMARY KEY,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            observation_id INTEGER NOT NULL REFERENCES observations(id),
            impact_count INTEGER NOT NULL DEFAULT 0 CHECK (impact_count >= 0)
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS withdrawal_preview_confirmations (
            preview_id INTEGER NOT NULL REFERENCES withdrawal_previews(id),
            confirmation_id INTEGER NOT NULL REFERENCES confirmations(id),
            PRIMARY KEY (preview_id, confirmation_id)
        )
    ''')


def save_preview(db: sqlite3.Connection, class_id: int, observation_id: int,
                 confirmation_ids: Iterable[int] | int = ()) -> PreviewContext:
    ids = frozenset(confirmation_ids) if not isinstance(confirmation_ids, int) else frozenset()
    count = confirmation_ids if isinstance(confirmation_ids, int) else len(ids)
    cursor = db.execute('''
        INSERT INTO withdrawal_previews(class_id, observation_id, impact_count)
        VALUES (?, ?, ?)
    ''', (class_id, observation_id, count))
    preview_id = cursor.lastrowid
    db.executemany('''
        INSERT INTO withdrawal_preview_confirmations(preview_id, confirmation_id)
        VALUES (?, ?)
    ''', ((preview_id, confirmation_id) for confirmation_id in sorted(ids)))
    return PreviewContext(preview_id, class_id, observation_id, count, ids)


def get_preview(db: sqlite3.Connection, preview_id: int) -> PreviewContext | None:
    row = db.execute('SELECT * FROM withdrawal_previews WHERE id = ?', (preview_id,)).fetchone()
    if row is None:
        return None
    members = db.execute('''
        SELECT confirmation_id FROM withdrawal_preview_confirmations
        WHERE preview_id = ?
    ''', (preview_id,)).fetchall()
    ids = frozenset(member['confirmation_id'] for member in members)
    return PreviewContext(row['id'], row['class_id'], row['observation_id'],
                          row['impact_count'], ids)


def matches_preview(context: PreviewContext, class_id: int, observation_id: int,
                    confirmation_ids: tuple[int, ...] | list[int]) -> bool:
    # 必须与预览时所见的确认号集合逐一相同；只比较数量会放过同人数的调包。
    return (context.class_id == class_id
            and context.observation_id == observation_id
            and context.confirmation_ids == frozenset(confirmation_ids))
