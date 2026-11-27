import argparse
from contextlib import closing
from dataclasses import dataclass
from html import escape
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import sqlite3
from urllib.parse import parse_qs, urlsplit

from closeout.receipt import read_edition, render_receipt
from closeout.seal import seal_class
from lesson.cards import get_published_card, list_published_cards
from lesson.forms import FormData, parse_identifier, parse_publish_form, render_combination, render_publish_form
from lesson.publish import publish_card
from practice.roster import list_classes, open_class
from practice.submission import submit_sample
from review.confirmations import confirm_sample
from review.observations import register_observation
from workbench.feedback import render_document, render_feedback, render_not_found
from workbench.review_forms import parse_confirmation_form, parse_observation_form
from workbench.sample_page import load_sample_page, next_sample_location, render_sample_page
from workbench.storage import initialize_database, open_database, read_transaction, write_transaction
from workbench.withdraw_page import preview_withdrawal, render_withdrawal, submit_withdrawal


@dataclass(frozen=True)
class _Response:
    status: int
    fragment: str = ''
    location: str | None = None


def _redirect(location: str) -> _Response:
    return _Response(303, location=location)


def _route_id(text: str) -> int:
    try:
        return parse_identifier(text)
    except ValueError as error:
        raise LookupError('页面编号无效') from error


def _home(db: sqlite3.Connection) -> str:
    sessions = ''.join(f'<li><a href="/classes/{item.id}">#{item.id} {escape(item.name)}</a></li>'
                       for item in list_classes(db))
    cards = ''.join(f'<li data-published-card="{card.id}"><a href="/cards/{card.id}">'
                    f'#{card.id} {escape(card.knot_type)}</a></li>'
                    for card in list_published_cards(db))
    session_list = f'<ul>{sessions}</ul>' if sessions else '<p>尚未开班。</p>'
    card_list = f'<ul>{cards}</ul>' if cards else '<p>尚无发布卡。</p>'
    return f'''
      <h1>课堂办理</h1>
      <section><h2>班次</h2>{session_list}
        <form method="post" action="/classes" data-role="open">
          <label>班名<input name="name" maxlength="120" required></label><button>开班</button>
        </form>
      </section>
      <section><h2>发布示范卡</h2>{render_publish_form()}{card_list}</section>
      <section><h2>复领结课件</h2>
        <form method="get" action="/editions" data-role="receipt">
          <label>结课号<input name="id" inputmode="numeric" required></label><button>复领</button>
        </form>
      </section>
    '''


def _render_observation_result(observation) -> str:
    base = f'/classes/{observation.class_id}'
    links = ''.join(f'<li><a href="{base}/samples/{sample_id}">样结 #{sample_id}</a></li>'
                    for sample_id in observation.sample_ids)
    return (f'<h1 data-recorded-observation="{observation.id}">已登记观察 #{observation.id}</h1>'
            f'<p>{escape(observation.label)} · {observation.item}</p><ul>{links}</ul>')


class _ClassroomServer(ThreadingHTTPServer):
    def __init__(self, database: Path, port: int, quiet: bool):
        self.database = database
        self.quiet = quiet
        super().__init__(('127.0.0.1', port), ClassroomHandler)


class ClassroomHandler(BaseHTTPRequestHandler):
    server: _ClassroomServer

    def log_message(self, format: str, *args) -> None:
        if not self.server.quiet:
            super().log_message(format, *args)

    def do_GET(self) -> None:
        self._handle('GET')

    def do_POST(self) -> None:
        self._handle('POST')

    def _read_form(self) -> FormData:
        try:
            length = int(self.headers.get('Content-Length', '0'))
        except ValueError as error:
            raise ValueError('表单长度无效') from error
        if not 0 <= length <= 131072:
            raise ValueError('表单长度超出允许范围')
        if length and self.headers.get_content_type() != 'application/x-www-form-urlencoded':
            raise ValueError('请以普通 HTML 表单提交')
        body = self.rfile.read(length)
        if len(body) != length:
            raise ValueError('表单内容未收齐')
        return FormData(parse_qs(body.decode('utf-8'), keep_blank_values=True, errors='strict'))

    def _handle(self, method: str) -> None:
        try:
            url = urlsplit(self.path)
            path = tuple(part for part in url.path.strip('/').split('/') if part)
            if method == 'POST':
                form = self._read_form()
                transaction = write_transaction
            else:
                form = FormData(parse_qs(url.query, keep_blank_values=True, errors='strict'))
                transaction = read_transaction
            with closing(open_database(self.server.database)) as db:
                with transaction(db):
                    response = self._dispatch(db, method, path, form)
        except LookupError as error:
            response = _Response(404, render_not_found(str(error)))
        except ValueError as error:
            response = _Response(422, '<h1>办理未完成</h1>' + render_feedback('invalid', str(error)))
        except sqlite3.Error as error:
            self.log_error('Database operation failed: %s', error)
            response = _Response(500, '<h1>办理未完成</h1>' + render_feedback('failure'))
        self._send(response)

    def _send(self, response: _Response) -> None:
        body = render_document(response.fragment).encode('utf-8') if response.fragment else b''
        self.send_response(response.status)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Cache-Control', 'no-store')
        if response.location is not None:
            self.send_header('Location', response.location)
        self.end_headers()
        if body:
            self.wfile.write(body)

    def _dispatch(self, db: sqlite3.Connection, method: str, path: tuple[str, ...],
                  form: FormData) -> _Response:
        match method, path:
            case 'GET', ():
                return _Response(200, _home(db))
            case 'POST', ('classes',):
                session = open_class(db, form.one('name'))
                return _redirect(f'/classes/{session.id}')
            case 'POST', ('cards',):
                card = publish_card(db, *parse_publish_form(form))
                return _redirect(f'/cards/{card.id}')
            case 'GET', ('cards', raw_card):
                card_id = _route_id(raw_card)
                card = get_published_card(db, card_id)
                if card is None:
                    raise LookupError(f'找不到示范卡 #{card_id}')
                heading = (f'<h1 data-card="{card.id}">示范卡 #{card.id} · '
                           f'{escape(card.knot_type)}</h1>')
                return _Response(200, heading + render_combination(card.combination))
            case 'GET', ('editions',):
                edition_id = form.identifier('id')
                return _redirect(f'/editions/{edition_id}')
            case 'GET', ('editions', raw_edition):
                receipt = read_edition(db, _route_id(raw_edition))
                return _Response(200, render_receipt(receipt))
            case _, ('classes', raw_class, *suffix):
                return self._class_route(db, method, _route_id(raw_class), suffix, form)
        raise LookupError('页面不存在')

    def _class_route(self, db: sqlite3.Connection, method: str, class_id: int,
                     suffix: list[str], form: FormData) -> _Response:
        base = f'/classes/{class_id}'
        match method, suffix:
            case 'GET', []:
                return _Response(200, render_sample_page(load_sample_page(db, class_id)))
            case 'GET', ['next']:
                return _redirect(next_sample_location(db, class_id))
            case 'POST', ['samples']:
                sample = submit_sample(db, class_id, form.identifier('card_id'),
                                       form.one('practice_name'), form.one('knot_name'))
                return _redirect(f'{base}/samples/{sample.id}')
            case 'GET', ['samples', raw_sample]:
                page = load_sample_page(db, class_id, _route_id(raw_sample))
                return _Response(200, render_sample_page(page))
            case 'POST', ['observations']:
                observation = register_observation(db, class_id, *parse_observation_form(form))
                return _Response(201, _render_observation_result(observation))
            case 'POST', ['samples', raw_sample, 'confirm']:
                sample_id = _route_id(raw_sample)
                if parse_confirmation_form(form) != sample_id:
                    raise ValueError('确认表单与样结不符')
                confirm_sample(db, class_id, sample_id)
                return _redirect(f'{base}/samples/{sample_id}')
            case 'POST', ['withdrawals', raw_observation, 'preview']:
                page = preview_withdrawal(db, class_id, _route_id(raw_observation))
                return _Response(page.status, render_withdrawal(db, page))
            case 'POST', ['withdrawals', raw_observation, 'submit']:
                page = submit_withdrawal(db, class_id, _route_id(raw_observation), form)
                return _Response(page.status, render_withdrawal(db, page))
            case 'POST', ['seal']:
                edition = seal_class(db, class_id)
                return _Response(201, render_receipt(read_edition(db, edition.id)))
        raise LookupError('班级办理页面不存在')


def create_server(database: str | Path, port: int = 0, *, quiet: bool = False) -> ThreadingHTTPServer:
    path = Path(database).resolve()
    with closing(open_database(path)) as db:
        initialize_database(db)
    return _ClassroomServer(path, port, quiet)


def main() -> None:
    parser = argparse.ArgumentParser(description='在本机运行青禾编绳课堂网页')
    parser.add_argument('--db', type=Path, default=Path('classroom.sqlite3'))
    parser.add_argument('--port', type=int, default=8000)
    options = parser.parse_args()
    with create_server(options.db, options.port) as server:
        print(f'http://127.0.0.1:{server.server_port}/', flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            return


if __name__ == '__main__':
    main()
