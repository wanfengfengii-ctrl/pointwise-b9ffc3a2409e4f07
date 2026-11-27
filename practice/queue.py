from collections.abc import Set
from dataclasses import dataclass
import sqlite3

from practice.samples import KnotSample, list_samples


@dataclass(frozen=True)
class QueueItem:
    sample: KnotSample
    waiting_position: int


def list_queue(db: sqlite3.Connection, class_id: int,
               eligible_sample_ids: Set[int]) -> tuple[QueueItem, ...]:
    waiting = (sample for sample in list_samples(db, class_id)
               if sample.id not in eligible_sample_ids)
    return tuple(QueueItem(sample, position)
                 for position, sample in enumerate(waiting, 1))


def next_queue_item(db: sqlite3.Connection, class_id: int,
                    eligible_sample_ids: Set[int]) -> QueueItem | None:
    return next(iter(list_queue(db, class_id, eligible_sample_ids)), None)
