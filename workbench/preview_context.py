from dataclasses import dataclass
import sqlite3


@dataclass(frozen=True)
class PreviewContext:
    id: int
    class_id: int
    observation_id: int
    impact_count: int


def create_preview_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS withdrawal_previews (
            id INTEGER PRIMARY KEY,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            observation_id INTEGER NOT NULL REFERENCES observations(id),
            impact_count INTEGER NOT NULL CHECK (impact_count >= 0)
        )
    ''')


def save_preview(db: sqlite3.Connection, class_id: int, observation_id: int,
                 impact_count: int) -> PreviewContext:
    cursor = db.execute('''
        INSERT INTO withdrawal_previews(class_id, observation_id, impact_count)
        VALUES (?, ?, ?)
    ''', (class_id, observation_id, impact_count))
    return PreviewContext(cursor.lastrowid, class_id, observation_id, impact_count)


def get_preview(db: sqlite3.Connection, preview_id: int) -> PreviewContext | None:
    row = db.execute('SELECT * FROM withdrawal_previews WHERE id = ?', (preview_id,)).fetchone()
    return PreviewContext(**dict(row)) if row is not None else None


def matches_preview(context: PreviewContext, class_id: int, observation_id: int,
                    confirmation_ids: tuple[int, ...]) -> bool:
    return (context.class_id == class_id and context.observation_id == observation_id
            and context.impact_count == len(set(confirmation_ids)))
