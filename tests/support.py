from contextlib import closing, contextmanager
from dataclasses import dataclass, field
from html.parser import HTMLParser
from http.client import HTTPConnection
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from urllib.parse import urlencode

from workbench.http import create_server
from workbench.storage import open_database, write_transaction


EXAMPLES = Path(__file__).resolve().parents[1] / 'examples'


@dataclass
class Form:
    role: str
    action: str
    method: str
    target: str | None
    hidden: list[tuple[str, str]] = field(default_factory=list)


class Page(HTMLParser):
    def __init__(self, status: int, text: str, location: str | None):
        super().__init__(convert_charrefs=True)
        self.status = status
        self.text = text
        self.location = location
        self.elements: list[dict[str, str | None]] = []
        self.forms: list[Form] = []
        self._current: Form | None = None
        self.feed(text)
        self.close()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if any(key.startswith('data-') for key in attrs):
            self.elements.append(attrs)
        if tag == 'form':
            self._current = Form(attrs['data-role'], attrs['action'],
                                 attrs.get('method', 'get'), attrs.get('data-target'))
            self.forms.append(self._current)
        if tag == 'input' and self._current is not None and attrs.get('type') == 'hidden':
            self._current.hidden.append((attrs['name'], attrs.get('value', '')))

    def handle_endtag(self, tag):
        if tag == 'form':
            self._current = None

    def records(self, attribute: str):
        return [element for element in self.elements if attribute in element]

    def one(self, attribute: str):
        records = self.records(attribute)
        if len(records) != 1:
            raise AssertionError(f'HTTP {self.status}，预期一项 {attribute}，实得 {records}')
        return records[0]

    def number(self, attribute: str) -> int:
        return int(self.one(attribute)[attribute])

    def form(self, role: str, target: int | None = None) -> Form:
        matches = [form for form in self.forms if form.role == role
                   and (target is None or form.target == str(target))]
        if len(matches) != 1:
            raise AssertionError(f'HTTP {self.status}，找不到唯一表单 {role}，目标 {target}')
        return matches[0]


def expect_status(page: Page, expected: int) -> Page:
    if page.status != expected:
        feedback = page.records('data-feedback')
        raise AssertionError(f'预期 HTTP {expected}，实得 {page.status} {feedback}')
    return page


class Browser:
    def __init__(self, port: int):
        self.port = port

    def request(self, method: str, path: str, fields=()) -> Page:
        headers = {}
        payload = urlencode(fields, doseq=True)
        body = None
        if method == 'POST':
            headers['Content-Type'] = 'application/x-www-form-urlencoded'
            body = payload.encode('ascii')
        elif payload:
            path += '?' + payload
        with closing(HTTPConnection('127.0.0.1', self.port, timeout=5)) as connection:
            connection.request(method, path, body=body, headers=headers)
            response = connection.getresponse()
            return Page(response.status, response.read().decode('utf-8'), response.getheader('Location'))

    def get(self, path: str) -> Page:
        return self.request('GET', path)

    def submit(self, form: Form, *, follow: bool = True, **values) -> Page:
        fields = [(name, value) for name, value in form.hidden if name not in values]
        fields.extend(values.items())
        page = self.request(form.method.upper(), form.action, fields)
        if follow and page.status == 303:
            if not page.location:
                raise AssertionError('303 响应没有 Location')
            return self.get(page.location)
        return page

    def open_class(self, name: str = '青禾社区周六班') -> int:
        page = self.submit(self.get('/').form('open'), name=name)
        return expect_status(page, 200).number('data-class')

    def publish(self, knot_type: str = '双钱结', direct: str = 'D',
                step_a: str = 'A', step_b: str = 'B') -> int:
        page = self.submit(self.get('/').form('publish'), knot_type=knot_type,
                           direct=direct, step_a=step_a, step_b=step_b)
        return expect_status(page, 200).number('data-card')

    def classroom(self, class_id: int) -> Page:
        return expect_status(self.get(f'/classes/{class_id}'), 200)

    def add_sample(self, class_id: int, card_id: int, practice_name: str, knot_name: str) -> int:
        page = self.submit(self.classroom(class_id).form('sample'), card_id=card_id,
                           practice_name=practice_name, knot_name=knot_name)
        return expect_status(page, 200).number('data-sample')

    def sample(self, class_id: int, sample_id: int) -> Page:
        return expect_status(self.get(f'/classes/{class_id}/samples/{sample_id}'), 200)

    def observe(self, class_id: int, item: str, label: str, sample_ids: list[int]) -> int:
        form = self.sample(class_id, sample_ids[0]).form('observe')
        page = self.submit(form, item=item, label=label, sample_id=sample_ids)
        return expect_status(page, 201).number('data-recorded-observation')

    def confirm(self, class_id: int, sample_id: int) -> Page:
        return self.submit(self.sample(class_id, sample_id).form('confirm'))

    def preview(self, class_id: int, sample_id: int, observation_id: int) -> Page:
        form = self.sample(class_id, sample_id).form('preview', observation_id)
        return expect_status(self.submit(form), 200)

    def withdraw(self, class_id: int, sample_id: int, observation_id: int) -> Page:
        preview = self.preview(class_id, sample_id, observation_id)
        return expect_status(self.submit(preview.form('withdraw')), 200)

    def seal(self, class_id: int) -> Page:
        return self.submit(self.classroom(class_id).form('seal'))


class ClassroomRun:
    def __init__(self, database: Path):
        self.database = database
        self._start()

    def _start(self) -> None:
        self.server = create_server(self.database, quiet=True)
        self.thread = Thread(target=self.server.serve_forever,
                             kwargs={'poll_interval': 0.02}, daemon=True)
        self.thread.start()
        self.browser = Browser(self.server.server_port)

    def close(self) -> None:
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        if self.thread.is_alive():
            raise RuntimeError('测试 HTTP 服务未结束')

    def reopen(self) -> Browser:
        self.close()
        self._start()
        return self.browser

    def rows(self, sql: str, parameters=()) -> list[tuple]:
        with closing(open_database(self.database)) as db:
            return [tuple(row) for row in db.execute(sql, parameters)]

    def execute(self, sql: str, parameters=()) -> None:
        with closing(open_database(self.database)) as db:
            with write_transaction(db):
                db.execute(sql, parameters)


@contextmanager
def live_classroom():
    with TemporaryDirectory(prefix='qinghe-class-') as directory:
        run = ClassroomRun(Path(directory) / 'classroom.sqlite3')
        try:
            yield run
        finally:
            run.close()


class ClassroomTestCase(unittest.TestCase):
    def setUp(self):
        self.run = self.enterContext(live_classroom())
        self.browser = self.run.browser

    def board(self, *names: str):
        class_id = self.browser.open_class()
        card_id = self.browser.publish()
        samples = tuple(self.browser.add_sample(class_id, card_id, '编绳练样', name) for name in names)
        return class_id, card_id, samples


def identifiers(page: Page, attribute: str) -> list[int]:
    return [int(record[attribute]) for record in page.records(attribute)]


def current_id(page: Page) -> int:
    return int(expect_status(page, 200).one('data-sample')['data-confirmation'])


def receipt_entries(page: Page) -> list[list[int]]:
    return [[int(row['data-receipt-sample']), int(row['data-source'])]
            for row in page.records('data-receipt-sample')]


def saturday_class(browser: Browser):
    fixture = json.loads((EXAMPLES / 'saturday.json').read_text(encoding='utf-8'))
    class_id = browser.open_class(fixture['class_name'])
    card_id = browser.publish(**fixture['card'])
    sample_ids = {sample['key']: browser.add_sample(class_id, card_id, sample['practice_name'],
                                                    sample['knot_name'])
                  for sample in fixture['samples']}
    observation_ids = {}

    def record(rows):
        for row in rows:
            scope = [sample_ids[key] for key in row['samples']]
            observation_ids[row['key']] = browser.observe(class_id, row['item'], row['label'], scope)

    record(fixture['observations_before_confirmation'])
    confirmations = {key: current_id(browser.confirm(class_id, sample_ids[key]))
                     for key in fixture['confirmation_order']}
    record(fixture['observations_after_confirmation'])
    return fixture, class_id, sample_ids, observation_ids, confirmations
