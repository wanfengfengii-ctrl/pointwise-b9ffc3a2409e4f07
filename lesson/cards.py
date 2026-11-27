from dataclasses import dataclass
import sqlite3

from lesson.rules import CheckCombination


@dataclass(frozen=True)
class DemoCard:
    id: int
    knot_type: str
    combination: CheckCombination


def create_card_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS cards (
            id INTEGER PRIMARY KEY,
            knot_type TEXT NOT NULL,
            direct TEXT NOT NULL,
            step_a TEXT NOT NULL,
            step_b TEXT NOT NULL,
            CHECK (step_a <> step_b)
        )
    ''')


def save_published_card(db: sqlite3.Connection, knot_type: str,
                        combination: CheckCombination) -> DemoCard:
    cursor = db.execute('''
        INSERT INTO cards(knot_type, direct, step_a, step_b)
        VALUES (?, ?, ?, ?)
    ''', (knot_type, *combination.items))
    return DemoCard(cursor.lastrowid, knot_type, combination)


def _card(row: sqlite3.Row) -> DemoCard:
    combination = CheckCombination(row['direct'], row['step_a'], row['step_b'])
    return DemoCard(row['id'], row['knot_type'], combination)


def get_published_card(db: sqlite3.Connection, card_id: int) -> DemoCard | None:
    row = db.execute('SELECT * FROM cards WHERE id = ?', (card_id,)).fetchone()
    return _card(row) if row is not None else None


def list_published_cards(db: sqlite3.Connection) -> tuple[DemoCard, ...]:
    return tuple(_card(row) for row in db.execute('SELECT * FROM cards ORDER BY id'))
