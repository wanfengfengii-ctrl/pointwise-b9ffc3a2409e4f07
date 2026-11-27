import sqlite3

from lesson.cards import DemoCard, save_published_card
from lesson.rules import CheckCombination, validate_combination


def publish_card(db: sqlite3.Connection, knot_type: str,
                 combination: CheckCombination) -> DemoCard:
    knot_type = knot_type.strip()
    if not 1 <= len(knot_type) <= 120:
        raise ValueError('样结类型须填写 1 至 120 字')
    validate_combination(combination)
    return save_published_card(db, knot_type, combination)
