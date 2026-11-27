from dataclasses import dataclass
import sqlite3

from review.qualification import Qualification


def create_basis_tables(db: sqlite3.Connection) -> None:
    # 旧版只存一个“主路径”的表保留建表语句，兼容已有数据库；
    # 新办理以 confirmation_basis_items 中当时全部完整依据为准。
    db.execute('''
        CREATE TABLE IF NOT EXISTS confirmation_primary_path (
            confirmation_id INTEGER PRIMARY KEY REFERENCES confirmations(id),
            path TEXT NOT NULL CHECK (path IN ('direct', 'steps'))
        )
    ''')
    db.execute('''
        CREATE TABLE IF NOT EXISTS confirmation_basis_items (
            confirmation_id INTEGER NOT NULL REFERENCES confirmations(id),
            group_kind TEXT NOT NULL
                CHECK (group_kind IN ('direct', 'step_a', 'step_b')),
            observation_id INTEGER NOT NULL REFERENCES observations(id),
            PRIMARY KEY (confirmation_id, group_kind, observation_id)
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


@dataclass(frozen=True)
class ConfirmationBasis:
    """确认时已成立的全部完整依据，按校验组保存逐条观察身份。

    direct 中每条记录各自构成一条完整直检路径；step_a 与 step_b 均非空时，
    两组中各取一条即构成一条完整分步路径。身份集合在确认时固定，
    后来补记的观察不属于这里。
    """

    direct: tuple[int, ...] = ()
    step_a: tuple[int, ...] = ()
    step_b: tuple[int, ...] = ()

    def survives(self, active_observation_ids: frozenset[int] | set[int]) -> bool:
        active = set(active_observation_ids)
        if any(observation_id in active for observation_id in self.direct):
            return True
        return (any(observation_id in active for observation_id in self.step_a)
                and any(observation_id in active for observation_id in self.step_b))

    def survives_without(self, active_observation_ids: frozenset[int] | set[int],
                        withdrawn_observation_id: int) -> bool:
        remaining = set(active_observation_ids)
        remaining.discard(withdrawn_observation_id)
        return self.survives(remaining)


def save_confirmation_basis(db: sqlite3.Connection, confirmation_id: int,
                            qualification: Qualification) -> None:
    rows: list[tuple[int, str, int]] = []
    # 每条直检记录都是独立完整路径，全部留存。
    rows.extend((confirmation_id, 'direct', observation_id)
                for observation_id in qualification.direct)
    # 分步路径只有在两项同时成立时才完整；两组身份整体留存，
    # 任意仍有效的 A 与任意仍有效的 B 可重新组成完整路径。
    if qualification.has_steps:
        rows.extend((confirmation_id, 'step_a', observation_id)
                    for observation_id in qualification.step_a)
        rows.extend((confirmation_id, 'step_b', observation_id)
                    for observation_id in qualification.step_b)
    db.executemany('''
        INSERT INTO confirmation_basis_items(confirmation_id, group_kind, observation_id)
        VALUES (?, ?, ?)
    ''', rows)


def load_confirmation_basis(db: sqlite3.Connection,
                            confirmation_id: int) -> ConfirmationBasis:
    rows = db.execute('''
        SELECT group_kind, observation_id
        FROM confirmation_basis_items
        WHERE confirmation_id = ?
        ORDER BY group_kind, observation_id
    ''', (confirmation_id,)).fetchall()
    groups: dict[str, list[int]] = {'direct': [], 'step_a': [], 'step_b': []}
    for row in rows:
        groups[row['group_kind']].append(row['observation_id'])
    return ConfirmationBasis(tuple(groups['direct']),
                             tuple(groups['step_a']),
                             tuple(groups['step_b']))


def active_basis_observation_ids(db: sqlite3.Connection,
                                 basis: ConfirmationBasis) -> frozenset[int]:
    members = tuple(set(basis.direct + basis.step_a + basis.step_b))
    if not members:
        return frozenset()
    marks = ','.join('?' for _ in members)
    rows = db.execute(f'''
        SELECT id FROM observations
        WHERE withdrawn = 0 AND id IN ({marks})
    ''', members).fetchall()
    return frozenset(row['id'] for row in rows)
