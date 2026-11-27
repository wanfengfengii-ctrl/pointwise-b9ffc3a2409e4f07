from collections.abc import Iterable
from dataclasses import dataclass
import sqlite3

from lesson.cards import get_published_card
from lesson.rules import CheckCombination
from practice.samples import KnotSample
from review.observations import Observation, list_sample_observations


@dataclass(frozen=True)
class Qualification:
    direct: tuple[int, ...]
    step_a: tuple[int, ...]
    step_b: tuple[int, ...]

    @property
    def has_steps(self) -> bool:
        return bool(self.step_a and self.step_b)

    @property
    def qualifies(self) -> bool:
        return bool(self.direct) or self.has_steps


def evaluate_paths(combination: CheckCombination, sample_id: int,
                   observations: Iterable[Observation]) -> Qualification:
    by_item: dict[str, set[int]] = {item: set() for item in combination.items}
    for observation in observations:
        if (not observation.withdrawn and sample_id in observation.sample_ids
                and observation.item in by_item):
            by_item[observation.item].add(observation.id)
    direct, first, second = (tuple(sorted(by_item[item])) for item in combination.items)
    return Qualification(direct, first, second)


def qualify_sample(db: sqlite3.Connection, sample: KnotSample) -> Qualification:
    card = get_published_card(db, sample.card_id)
    if card is None:
        raise LookupError(f'找不到示范卡 #{sample.card_id}')
    observations = list_sample_observations(db, sample.class_id, sample.id)
    return evaluate_paths(card.combination, sample.id, observations)
