from collections.abc import Iterable
from dataclasses import dataclass
import sqlite3
from typing import Literal

from review.basis import (active_basis_observation_ids, load_confirmation_basis)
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
    scope = set(observation.sample_ids)
    affected = []
    for confirmation in list_current_confirmations(db, class_id):
        if confirmation.sample_id not in scope:
            continue
        # 只重新计算确认时固定下来的全部完整依据：撤下这一条后，
        # 若仍有任一路径完整（组内仍有有效身份），原确认保留。
        basis = load_confirmation_basis(db, confirmation.id)
        active_ids = active_basis_observation_ids(db, basis)
        if not basis.survives_without(active_ids, observation.id):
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
