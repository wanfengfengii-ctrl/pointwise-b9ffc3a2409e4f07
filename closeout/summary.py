from collections.abc import Iterable
from dataclasses import asdict, dataclass
import json

from closeout.eligibility import EligibleSample


@dataclass(frozen=True)
class CloseoutRow:
    sample_id: int
    registration_order: int
    practice_name: str
    knot_name: str
    card_id: int
    confirmation_id: int


def build_summary(eligible_samples: Iterable[EligibleSample]) -> tuple[CloseoutRow, ...]:
    rows = []
    for candidate in eligible_samples:
        sample = candidate.sample
        rows.append(CloseoutRow(sample.id, sample.registration_order, sample.practice_name,
                                sample.knot_name, sample.card_id, candidate.confirmation_id))
    return tuple(rows)


def encode_summary(class_id: int, class_name: str, rows: tuple[CloseoutRow, ...]) -> str:
    payload = {'class_id': class_id, 'class_name': class_name,
               'rows': [asdict(row) for row in rows]}
    return json.dumps(payload, ensure_ascii=False, separators=(',', ':'))
