from dataclasses import dataclass
from html import escape

from lesson.rules import CHECK_ITEM_NAMES, CheckCombination


def parse_identifier(text: str) -> int:
    if not (text.isascii() and text.isdecimal() and len(text) <= 19):
        raise ValueError('编号须为正整数')
    result = int(text)
    if not 0 < result <= 2**63 - 1:
        raise ValueError('编号超出范围')
    return result


@dataclass(frozen=True)
class FormData:
    fields: dict[str, list[str]]

    def one(self, name: str) -> str:
        values = self.fields.get(name, [])
        if len(values) != 1:
            raise ValueError(f'请提交一项 {name}')
        return values[0].strip()

    def identifier(self, name: str) -> int:
        return parse_identifier(self.one(name))

    def identifiers(self, name: str) -> tuple[int, ...]:
        return tuple(parse_identifier(value) for value in self.fields.get(name, []))


def parse_publish_form(form: FormData) -> tuple[str, CheckCombination]:
    return form.one('knot_type'), CheckCombination(
        form.one('direct'), form.one('step_a'), form.one('step_b'),
    )


def _item_select(name: str, caption: str, default: str) -> str:
    options = []
    for code, label in CHECK_ITEM_NAMES.items():
        selected = ' selected' if code == default else ''
        options.append(f'<option value="{code}"{selected}>{code} · {escape(label)}</option>')
    return f'<label>{caption}<select name="{name}">{"".join(options)}</select></label>'


def render_publish_form() -> str:
    direct = _item_select('direct', '直接校验', 'D')
    first = _item_select('step_a', '分步第一项', 'A')
    second = _item_select('step_b', '分步第二项', 'B')
    return f'''
        <form method="post" action="/cards" data-role="publish">
          <label>样结类型<input name="knot_type" maxlength="120" required></label>
          {direct}{first}{second}
          <button>发布示范卡</button>
        </form>
    '''


def render_combination(combination: CheckCombination) -> str:
    direct, first, second = (f'{code} · {escape(CHECK_ITEM_NAMES[code])}'
                              for code in combination.items)
    return f'<p>直接路径为 {direct}。分步路径须同时满足 {first} 与 {second}。</p>'
