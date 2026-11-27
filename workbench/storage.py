from contextlib import contextmanager
from pathlib import Path
import sqlite3

from closeout.seal import create_edition_tables
from lesson.cards import create_card_tables
from practice.roster import create_roster_tables
from practice.samples import create_sample_tables
from review.basis import create_basis_tables
from review.confirmations import create_confirmation_tables
from review.observations import create_observation_tables
from workbench.preview_context import create_preview_tables


def open_database(path: str | Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, isolation_level=None, timeout=5)
    db.row_factory = sqlite3.Row
    db.execute('PRAGMA foreign_keys = ON')
    return db


@contextmanager
def _transaction(db: sqlite3.Connection, begin: str):
    db.execute(begin)
    try:
        yield db
        db.commit()
    except BaseException:
        if db.in_transaction:
            db.rollback()
        raise


def read_transaction(db: sqlite3.Connection):
    return _transaction(db, 'BEGIN')


def write_transaction(db: sqlite3.Connection):
    return _transaction(db, 'BEGIN IMMEDIATE')


def initialize_database(db: sqlite3.Connection) -> None:
    with write_transaction(db):
        create_roster_tables(db)
        create_card_tables(db)
        create_sample_tables(db)
        create_observation_tables(db)
        create_confirmation_tables(db)
        create_basis_tables(db)
        create_preview_tables(db)
        create_edition_tables(db)
