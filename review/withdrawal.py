from collections.abc import Iterable
from dataclasses import dataclass
import sqlite3
from typing import Literal

from lesson.cards import get_published_card
from review.basis import load_primary_path
from review.confirmations import Confirmation, list_current_confirmations, return_confirmations
from review.observations import Observation, get_observation, mark_observation_withdrawn


@dataclass(frozen=True)
class WithdrawalImpact:
    observation: Observation
    confirmations: tuple[Confirmation, ...]

    @property
    def confirmation_ids(self) -> tuple[int, ...]:
        return tuple(confirmation.id for confirmation in self.confirmations)


@dataclass(frozen=True)
class WithdrawalResult:
    state: Literal['withdrawn', 'changed', 'inactive']
    impact: WithdrawalImpact


def find_withdrawal_impact(db: sqlite3.Connection, class_id: int,
                           observation_id: int) -> WithdrawalImpact:
    observation = get_observation(db, class_id, observation_id)
    if observation is None:
        raise LookupError(f'该班找不到观察记录 #{observation_id}')
    if observation.withdrawn:
        return WithdrawalImpact(observation, ())
    card = get_published_card(db, observation.card_id)
    if card is None:
        raise LookupError(f'找不到示范卡 #{observation.card_id}')
    combination = card.combination
    scope = set(observation.sample_ids)
    affected = []
    for confirmation in list_current_confirmations(db, class_id):
        if confirmation.sample_id not in scope:
            continue
        path = load_primary_path(db, confirmation.id)
        items = ((combination.direct,) if path == 'direct'
                 else (combination.step_a, combination.step_b))
        if observation.item in items:
            affected.append(confirmation)
    return WithdrawalImpact(observation, tuple(affected))


def withdraw_observation(db: sqlite3.Connection, class_id: int, observation_id: int,
                         expected_confirmation_ids: Iterable[int]) -> WithdrawalResult:
    impact = find_withdrawal_impact(db, class_id, observation_id)
    if impact.observation.withdrawn:
        return WithdrawalResult('inactive', impact)
    if frozenset(impact.confirmation_ids) != frozenset(expected_confirmation_ids):
        return WithdrawalResult('changed', impact)
    if not mark_observation_withdrawn(db, class_id, observation_id):
        raise sqlite3.IntegrityError('观察状态未成功写入')
    return_confirmations(db, impact.confirmation_ids, observation_id)
    return WithdrawalResult('withdrawn', impact)
