from collections.abc import Iterable
from dataclasses import dataclass
import sqlite3

from lesson.cards import get_published_card
from lesson.rules import CHECK_ITEM_NAMES
from practice.roster import require_class
from practice.samples import get_sample


@dataclass(frozen=True)
class Observation:
    id: int
    class_id: int
    card_id: int
    item: str
    label: str
    sample_ids: tuple[int, ...]
    withdrawn: bool


def create_observation_tables(db: sqlite3.Connection) -> None:
    db.execute('''
        CREATE TABLE IF NOT EXISTS observations (
            id INTEGER PRIMARY KEY,
            class_id INTEGER NOT NULL REFERENCES classes(id),
            card_id INTEGER NOT NULL REFERENCES cards(id),
            item TEXT NOT NULL,
            label TEXT NOT NULL,
            withdrawn INTEGER NOT NULL DEFAULT 0 CHECK (withdrawn IN (0, 1))
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS observation_samples (
            observation_id INTEGER NOT NULL REFERENCES observations(id),
            sample_id INTEGER NOT NULL REFERENCES samples(id),
            PRIMARY KEY (observation_id, sample_id)
        )
    ''')
    db.execute('''
        CREATE INDEX IF NOT EXISTS observation_samples_by_sample
        ON observation_samples(sample_id, observation_id)
    ''')


def register_observation(db: sqlite3.Connection, class_id: int, item: str,
                         label: str, sample_ids: Iterable[int]) -> Observation:
    require_class(db, class_id)
    label = label.strip()
    if not 1 <= len(label) <= 120:
        raise ValueError('观察记录名须填写 1 至 120 字')
    if item not in CHECK_ITEM_NAMES:
        raise ValueError(f'未知校验项 {item}')
    scope = tuple(sorted(set(sample_ids)))
    if not scope:
        raise ValueError('至少选择一个实际观察的样结')
    targets = []
    for sample_id in scope:
        sample = get_sample(db, class_id, sample_id)
        if sample is None:
            raise ValueError(f'样结 #{sample_id} 不适用于该班的观察')
        targets.append(sample)
    card_id = targets[0].card_id
    if any(sample.card_id != card_id for sample in targets):
        raise ValueError('同次观察的样结须使用同一发布卡')
    card = get_published_card(db, card_id)
    if card is None or item not in card.combination.items:
        raise ValueError('所选校验项不适用于这些样结的发布卡')
    cursor = db.execute('''
        INSERT INTO observations(class_id, card_id, item, label) VALUES (?, ?, ?, ?)
    ''', (class_id, card_id, item, label))
    observation_id = cursor.lastrowid
    db.executemany('INSERT INTO observation_samples VALUES (?, ?)',
                   ((observation_id, sample_id) for sample_id in scope))
    return Observation(observation_id, class_id, card_id, item, label, scope, False)


def _observation(db: sqlite3.Connection, row: sqlite3.Row) -> Observation:
    scope = db.execute('''
        SELECT sample_id FROM observation_samples WHERE observation_id = ? ORDER BY sample_id
    ''', (row['id'],))
    return Observation(row['id'], row['class_id'], row['card_id'], row['item'],
                       row['label'], tuple(member['sample_id'] for member in scope),
                       bool(row['withdrawn']))


def get_observation(db: sqlite3.Connection, class_id: int,
                    observation_id: int) -> Observation | None:
    row = db.execute('SELECT * FROM observations WHERE class_id = ? AND id = ?',
                     (class_id, observation_id)).fetchone()
    return _observation(db, row) if row is not None else None


def list_sample_observations(db: sqlite3.Connection, class_id: int,
                             sample_id: int) -> tuple[Observation, ...]:
    rows = db.execute('''
        SELECT o.* FROM observation_samples AS member
        JOIN observations AS o ON o.id = member.observation_id
        WHERE member.sample_id = ? AND o.class_id = ? ORDER BY o.id
    ''', (sample_id, class_id))
    return tuple(_observation(db, row) for row in rows)


def mark_observation_withdrawn(db: sqlite3.Connection, class_id: int,
                               observation_id: int) -> bool:
    cursor = db.execute('''
        UPDATE observations SET withdrawn = 1
        WHERE class_id = ? AND id = ? AND withdrawn = 0
    ''', (class_id, observation_id))
    return cursor.rowcount == 1
