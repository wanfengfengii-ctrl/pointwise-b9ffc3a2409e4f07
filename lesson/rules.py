from dataclasses import dataclass


CHECK_ITEM_NAMES = {
    'D': '整体直检',
    'A': '走线复核',
    'B': '收束复核',
}


@dataclass(frozen=True)
class CheckCombination:
    direct: str
    step_a: str
    step_b: str

    @property
    def items(self) -> tuple[str, str, str]:
        return self.direct, self.step_a, self.step_b


def validate_combination(combination: CheckCombination) -> None:
    unknown = sorted(set(combination.items).difference(CHECK_ITEM_NAMES))
    if unknown:
        raise ValueError('未知校验项 ' + '、'.join(unknown))
    if combination.step_a == combination.step_b:
        raise ValueError('两项分步校验必须不同')
