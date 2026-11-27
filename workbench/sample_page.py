from dataclasses import dataclass
from html import escape
import sqlite3

from lesson.cards import DemoCard, get_published_card, list_published_cards
from lesson.forms import render_combination
from practice.queue import QueueItem, list_queue, next_queue_item
from practice.roster import ClassSession, require_class
from practice.samples import KnotSample, list_samples, require_sample
from review.confirmations import Confirmation, get_current_confirmation, list_current_confirmations
from review.observations import Observation, list_sample_observations
from workbench.review_forms import render_observation_actions, render_review_forms


@dataclass(frozen=True)
class ClassroomPage:
    session: ClassSession
    cards: tuple[DemoCard, ...]
    waiting: tuple[QueueItem, ...]
    samples: tuple[KnotSample, ...]
    eligible_ids: frozenset[int]


@dataclass(frozen=True)
class SamplePage:
    session: ClassSession
    sample: KnotSample
    card: DemoCard
    confirmation: Confirmation | None
    observations: tuple[Observation, ...]
    candidates: tuple[KnotSample, ...]


def load_sample_page(db: sqlite3.Connection, class_id: int,
                     sample_id: int | None = None) -> ClassroomPage | SamplePage:
    session = require_class(db, class_id)
    samples = list_samples(db, class_id)
    if sample_id is None:
        eligible = frozenset(confirmation.sample_id
                             for confirmation in list_current_confirmations(db, class_id))
        return ClassroomPage(session, list_published_cards(db),
                             list_queue(db, class_id, eligible), samples, eligible)
    sample = require_sample(db, class_id, sample_id)
    card = get_published_card(db, sample.card_id)
    if card is None:
        raise LookupError(f'找不到示范卡 #{sample.card_id}')
    candidates = tuple(candidate for candidate in samples if candidate.card_id == card.id)
    confirmation = get_current_confirmation(db, class_id, sample_id)
    observations = list_sample_observations(db, class_id, sample_id)
    return SamplePage(session, sample, card, confirmation, observations, candidates)


def next_sample_location(db: sqlite3.Connection, class_id: int) -> str:
    require_class(db, class_id)
    base = f'/classes/{class_id}'
    eligible = {confirmation.sample_id for confirmation in list_current_confirmations(db, class_id)}
    item = next_queue_item(db, class_id, eligible)
    return base if item is None else f'{base}/samples/{item.sample.id}'


def _sample_link(sample: KnotSample) -> str:
    return (f'<a href="/classes/{sample.class_id}/samples/{sample.id}">'
            f'#{sample.id} {escape(sample.knot_name)}</a> · {escape(sample.practice_name)}')


def _render_classroom(page: ClassroomPage) -> str:
    session = page.session
    base = f'/classes/{session.id}'
    options = ''.join(f'<option value="{card.id}">#{card.id} {escape(card.knot_type)}</option>'
                      for card in page.cards)
    submission = '<p>请先在首页发布示范卡。</p>'
    if options:
        submission = f'''
          <form method="post" action="{base}/samples" data-role="sample">
            <label>示范卡<select name="card_id">{options}</select></label>
            <label>练样名<input name="practice_name" maxlength="120" required></label>
            <label>样结名<input name="knot_name" maxlength="120" required></label>
            <button>接收练样</button>
          </form>
        '''
    waiting_rows = []
    for entry in page.waiting:
        sample = entry.sample
        waiting_rows.append(
            f'<li data-queue-sample="{sample.id}" data-registration="{sample.registration_order}">'
            f'{_sample_link(sample)} · 示范卡 #{sample.card_id}</li>'
        )
    waiting = '<p>当前没有待复核样结。</p>'
    if waiting_rows:
        waiting = (f'<p><a href="{base}/next" data-next="{session.id}">打开下一件</a></p>'
                   f'<ol>{"".join(waiting_rows)}</ol>')
    ready = ''.join(f'<li data-ready-sample="{sample.id}">{_sample_link(sample)}</li>'
                    for sample in page.samples if sample.id in page.eligible_ids)
    ready_list = f'<ul>{ready}</ul>' if ready else '<p>当前没有可交验样结。</p>'
    return f'''
      <h1 data-class="{session.id}">{escape(session.name)}</h1>
      <section><h2>送交练样</h2>{submission}</section>
      <section><h2>待复核</h2>{waiting}</section>
      <section><h2>可交验</h2>{ready_list}
        <form method="post" action="{base}/seal" data-role="seal"><button>封存结课件</button></form>
      </section>
    '''


def render_sample_page(page: ClassroomPage | SamplePage) -> str:
    if isinstance(page, ClassroomPage):
        return _render_classroom(page)
    sample = page.sample
    confirmation = page.confirmation
    confirmation_id = str(confirmation.id) if confirmation else ''
    status = 'eligible' if confirmation else 'pending'
    status_text = f'可交验 · 确认 #{confirmation_id}' if confirmation else '待复核'
    latest_active = {record.item: record.id for record in page.observations if not record.withdrawn}
    observations = ''.join(render_observation_actions(record, latest_active.get(record.item, record.id))
                           for record in page.observations)
    records = f'<ul class="records">{observations}</ul>' if observations else '<p>尚无观察记录。</p>'
    return f'''
      <p><a href="/classes/{page.session.id}">{escape(page.session.name)}待办</a></p>
      <article data-sample="{sample.id}" data-registration="{sample.registration_order}"
               data-card-id="{page.card.id}" data-status="{status}" data-confirmation="{confirmation_id}">
        <h1>{escape(sample.knot_name)} <small>#{sample.id}</small></h1>
        <p>{escape(sample.practice_name)} · 第 {sample.registration_order} 件 · {status_text}</p>
        <h2><a href="/cards/{page.card.id}">示范卡 #{page.card.id} · {escape(page.card.knot_type)}</a></h2>
        {render_combination(page.card.combination)}
      </article>
      <section><h2>逐条观察</h2>{records}</section>
      {render_review_forms(sample, page.card, page.candidates)}
    '''
