from html import escape

from lesson.cards import DemoCard
from lesson.forms import FormData
from lesson.rules import CHECK_ITEM_NAMES
from practice.samples import KnotSample
from review.observations import Observation


def parse_observation_form(form: FormData) -> tuple[str, str, tuple[int, ...]]:
    return form.one('item'), form.one('label'), form.identifiers('sample_id')


def parse_confirmation_form(form: FormData) -> int:
    return form.identifier('sample_id')


def render_review_forms(sample: KnotSample, card: DemoCard,
                        candidates: tuple[KnotSample, ...]) -> str:
    items = dict.fromkeys(card.combination.items)
    options = ''.join(f'<option value="{item}">{item} · {escape(CHECK_ITEM_NAMES[item])}</option>'
                      for item in items)
    choices = []
    for candidate in candidates:
        checked = ' checked' if sample.id == candidate.id else ''
        choices.append(
            f'<label class="choice"><input type="checkbox" name="sample_id" '
            f'value="{candidate.id}"{checked}> #{candidate.id} '
            f'{escape(candidate.knot_name)} · {escape(candidate.practice_name)}</label>'
        )
    base = f'/classes/{sample.class_id}'
    return f'''
      <section><h2>登记观察</h2>
        <form method="post" action="{base}/observations" data-role="observe">
          <label>校验项<select name="item">{options}</select></label>
          <label>记录名称<input name="label" maxlength="120" required></label>
          <fieldset><legend>本次实际观察的样结</legend>{''.join(choices)}</fieldset>
          <button>登记这一条观察</button>
        </form>
      </section>
      <section><h2>确认样结</h2>
        <form method="post" action="{base}/samples/{sample.id}/confirm" data-role="confirm">
          <input type="hidden" name="sample_id" value="{sample.id}">
          <button>提交确认</button>
        </form>
      </section>
    '''


def render_observation_actions(observation: Observation) -> str:
    state = 'withdrawn' if observation.withdrawn else 'active'
    state_label = '已撤' if observation.withdrawn else '有效'
    scope = '、'.join(f'#{sample_id}' for sample_id in observation.sample_ids)
    action = ''
    if not observation.withdrawn:
        target = (f'/classes/{observation.class_id}/withdrawals/'
                  f'{observation.id}/preview')
        action = (f'<form method="post" action="{target}" data-role="preview" '
                  f'data-target="{observation.id}"><button>预览撤下记录 #{observation.id}</button></form>')
    item = escape(CHECK_ITEM_NAMES[observation.item])
    label = escape(observation.label)
    return (f'<li data-observation="{observation.id}" data-item="{observation.item}" '
            f'data-state="{state}"><strong>#{observation.id} {label}</strong> · '
            f'{item} · {state_label}<br>适用样结 {scope}{action}</li>')
