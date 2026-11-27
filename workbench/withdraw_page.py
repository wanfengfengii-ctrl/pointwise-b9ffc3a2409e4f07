from dataclasses import dataclass
from html import escape
import sqlite3

from lesson.forms import FormData
from lesson.rules import CHECK_ITEM_NAMES
from practice.samples import require_sample
from review.withdrawal import WithdrawalImpact, find_withdrawal_impact, withdraw_observation
from workbench.feedback import render_feedback
from workbench.preview_context import PreviewContext, get_preview, matches_preview, save_preview


@dataclass(frozen=True)
class WithdrawalPage:
    state: str
    impact: WithdrawalImpact
    context: PreviewContext | None = None

    @property
    def status(self) -> int:
        return 409 if self.state in ('changed', 'inactive') else 200


def preview_withdrawal(db: sqlite3.Connection, class_id: int,
                       observation_id: int) -> WithdrawalPage:
    impact = find_withdrawal_impact(db, class_id, observation_id)
    if impact.observation.withdrawn:
        return WithdrawalPage('inactive', impact)
    context = save_preview(db, class_id, observation_id, impact.confirmation_ids)
    return WithdrawalPage('preview', impact, context)


def submit_withdrawal(db: sqlite3.Connection, class_id: int, observation_id: int,
                      form: FormData) -> WithdrawalPage:
    context = get_preview(db, form.identifier('preview_id'))
    shown_ids = form.identifiers('confirmation_id')
    # 表单所见范围必须与原预览逐一相同；编号、目标或名单被调包都按 422 拒绝。
    if context is None or not matches_preview(context, class_id, observation_id, shown_ids):
        raise ValueError('表单与原撤证预览不符，请从具体记录重新预览')
    # 领域层在同一写事务中重新计算确认依据：当前范围与预览一致才真正撤下退回，
    # 否则返回 changed 与最新名单，不写入任何业务状态。
    result = withdraw_observation(db, class_id, observation_id, shown_ids)
    refreshed = None
    if result.state == 'changed':
        refreshed = save_preview(db, class_id, observation_id, result.impact.confirmation_ids)
    return WithdrawalPage(result.state, result.impact, refreshed)


def _render_scope(db: sqlite3.Connection, impact: WithdrawalImpact, state: str) -> str:
    if state == 'inactive':
        return ''
    if not impact.confirmations:
        if state == 'withdrawn':
            return '<p>本次未退回任何确认。</p>'
        return '<p>撤下这条记录不会使任何确认退回。</p>'
    rows = []
    for confirmation in impact.confirmations:
        sample = require_sample(db, impact.observation.class_id, confirmation.sample_id)
        rows.append(f'<li data-returned-confirmation="{confirmation.id}" '
                    f'data-returned-sample="{sample.id}">样结 #{sample.id} '
                    f'{escape(sample.knot_name)} · 确认 #{confirmation.id}</li>')
    heading = '已退回的确认' if state == 'withdrawn' else '将退回的确认'
    return f'<h2>{heading}</h2><ol>{"".join(rows)}</ol>'


def render_withdrawal(db: sqlite3.Connection, page: WithdrawalPage) -> str:
    observation = page.impact.observation
    base = f'/classes/{observation.class_id}'
    notice = '' if page.state == 'preview' else render_feedback(page.state)
    scope = _render_scope(db, page.impact, page.state)
    form = ''
    if page.context is not None:
        fields = ''.join(f'<input type="hidden" name="confirmation_id" value="{value}">'
                         for value in page.impact.confirmation_ids)
        button = '按最新范围确认撤下' if page.state == 'changed' else '确认撤下这条记录'
        form = f'''
          <form method="post" action="{base}/withdrawals/{observation.id}/submit"
                data-role="withdraw" data-target="{observation.id}">
            <input type="hidden" name="preview_id" value="{page.context.id}">{fields}
            <button>{button}</button>
          </form>
        '''
    return f'''
      <section data-withdrawal="{page.state}" data-target="{observation.id}">
        <h1>撤证 · 记录 #{observation.id}</h1>
        <p>{escape(observation.label)} · {escape(CHECK_ITEM_NAMES[observation.item])}</p>
        {notice}{scope}{form}
        <p><a href="{base}">返回班级待办</a></p>
      </section>
    '''
