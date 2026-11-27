from dataclasses import dataclass
from html import escape
import json
import sqlite3

from closeout.seal import SealedEdition, load_edition_snapshot
from closeout.summary import CloseoutRow


@dataclass(frozen=True)
class EditionReceipt:
    edition: SealedEdition
    class_name: str
    rows: tuple[CloseoutRow, ...]


def read_edition(db: sqlite3.Connection, edition_id: int) -> EditionReceipt:
    edition = load_edition_snapshot(db, edition_id)
    if edition is None:
        raise LookupError(f'找不到结课件 #{edition_id}')
    try:
        body = json.loads(edition.snapshot)
        if edition.format_version == 1:
            rows = tuple(CloseoutRow(row['sample'], row['position'], row['practice'], row['knot'],
                                     row['card'], row['confirmation']) for row in body['samples'])
            return EditionReceipt(edition, body['class'], rows)
        rows = tuple(CloseoutRow(**row) for row in body['rows'])
        return EditionReceipt(edition, body['class_name'], rows)
    except (KeyError, TypeError, ValueError) as error:
        raise sqlite3.DatabaseError(f'无法读取结课件 #{edition_id} 的快照') from error


def render_receipt(receipt: EditionReceipt) -> str:
    edition = receipt.edition
    rows = []
    for row in receipt.rows:
        rows.append(f'<tr data-receipt-sample="{row.sample_id}" data-source="{row.confirmation_id}" '
                    f'data-card-id="{row.card_id}" data-registration="{row.registration_order}">'
                    f'<td>{row.registration_order}</td><td>#{row.sample_id} {escape(row.knot_name)}</td>'
                    f'<td>{escape(row.practice_name)}</td><td>#{row.card_id}</td>'
                    f'<td>#{row.confirmation_id}</td></tr>')
    if rows:
        roster = ('<div class="table-scroll"><table><caption>封存名单</caption><thead><tr>'
                  '<th scope="col">送样顺序</th><th scope="col">样结</th><th scope="col">练样</th>'
                  '<th scope="col">示范卡</th><th scope="col">确认出处</th></tr></thead>'
                  f'<tbody>{"".join(rows)}</tbody></table></div>')
    else:
        roster = '<p>封存名单为空。</p>'
    return f'''
      <section data-edition="{edition.id}" data-class="{edition.class_id}"
               data-format="{edition.format_version}">
        <h1>结课件 #{edition.id}</h1>
        <p>{escape(receipt.class_name)} · 班次 #{edition.class_id}</p>
        {roster}
        <p><a href="/editions/{edition.id}">按此编号复领</a> ·
        <a href="/classes/{edition.class_id}">返回班级</a></p>
      </section>
    '''
