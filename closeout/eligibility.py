from dataclasses import dataclass
import sqlite3

from practice.samples import KnotSample, list_samples
from review.confirmations import list_current_confirmations


@dataclass(frozen=True)
class EligibleSample:
    sample: KnotSample
    confirmation_id: int


def list_eligible_samples(db: sqlite3.Connection, class_id: int) -> tuple[EligibleSample, ...]:
    current = {confirmation.sample_id: confirmation.id
               for confirmation in list_current_confirmations(db, class_id)}
    return tuple(EligibleSample(sample, current[sample.id])
                 for sample in list_samples(db, class_id) if sample.id in current)
