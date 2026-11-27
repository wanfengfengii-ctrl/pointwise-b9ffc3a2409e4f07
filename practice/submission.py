import sqlite3

from lesson.cards import get_published_card
from practice.roster import require_class
from practice.samples import KnotSample, save_sample


def submit_sample(db: sqlite3.Connection, class_id: int, card_id: int,
                  practice_name: str, knot_name: str) -> KnotSample:
    require_class(db, class_id)
    if get_published_card(db, card_id) is None:
        raise ValueError(f'示范卡 #{card_id} 尚未发布')
    practice_name = practice_name.strip()
    knot_name = knot_name.strip()
    if not 1 <= len(practice_name) <= 120 or not 1 <= len(knot_name) <= 120:
        raise ValueError('练样名与样结名均须填写 1 至 120 字')
    return save_sample(db, class_id, card_id, practice_name, knot_name)
