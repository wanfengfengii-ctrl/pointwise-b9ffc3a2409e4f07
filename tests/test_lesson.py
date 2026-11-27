from contextlib import closing

from tests.support import ClassroomTestCase, expect_status, identifiers
from workbench.storage import initialize_database, open_database


class LessonTests(ClassroomTestCase):
    def test_v1_duplicate_steps_do_not_publish(self):
        browser = self.browser
        class_id = browser.open_class()
        form = browser.get('/').form('publish')
        page = browser.submit(form, knot_type='无效示范', direct='D', step_a='A', step_b='A')
        self.assertEqual(page.status, 422)
        self.assertIn('两项分步校验必须不同', page.text)
        self.assertEqual(identifiers(browser.get('/'), 'data-published-card'), [])
        self.assertEqual(browser.get('/cards/1').status, 404)
        self.assertEqual(identifiers(browser.classroom(class_id), 'data-queue-sample'), [])

    def test_v1_unknown_item_does_not_allocate_a_card(self):
        form = self.browser.get('/').form('publish')
        result = self.browser.submit(form, knot_type='未发行示范', direct='X', step_a='A', step_b='B')
        self.assertEqual(result.status, 422)
        self.assertIn('未知校验项 X', result.text)
        self.assertEqual(self.run.rows('SELECT id FROM cards'), [])
        self.assertEqual(self.browser.publish(), 1)

    def test_v1_unpublished_card_cannot_register_a_sample(self):
        class_id = self.browser.open_class()
        card_id = self.browser.publish()
        form = self.browser.classroom(class_id).form('sample')
        response = self.browser.submit(form, card_id=card_id + 1,
                                       practice_name='试送样', knot_name='名为青线')
        self.assertEqual(response.status, 422)
        self.assertIn('尚未发布', response.text)
        self.assertEqual(self.run.rows('SELECT id FROM samples'), [])
        self.assertEqual(identifiers(self.browser.classroom(class_id), 'data-queue-sample'), [])

    def test_v2_same_names_lead_to_independent_ordered_samples(self):
        browser = self.browser
        class_id, card_id, (first, second) = self.board('同名样结', '同名样结')
        self.assertNotEqual(first, second)
        class_page = browser.classroom(class_id)
        self.assertEqual(identifiers(class_page, 'data-queue-sample'), [first, second])
        self.assertEqual(identifiers(class_page, 'data-registration'), [1, 2])
        url = class_page.one('data-next')['href']
        self.assertEqual(expect_status(browser.get(url), 303).location, f'/classes/{class_id}/samples/{first}')
        browser.observe(class_id, 'D', '第一件的直检', [first])
        expect_status(browser.confirm(class_id, first), 200)
        self.assertEqual(expect_status(browser.get(url), 303).location, f'/classes/{class_id}/samples/{second}')
        row = browser.sample(class_id, second).one('data-sample')
        self.assertEqual(row['data-card-id'], str(card_id))
        self.assertEqual(row['data-status'], 'pending')

    def test_v2_reopen_preserves_identifiers_and_continues_order(self):
        class_id, card_id, (first, second) = self.board('同名样结', '同名样结')
        with closing(open_database(self.run.database)) as db:
            initialize_database(db)
            initialize_database(db)
        browser = self.run.reopen()
        third = browser.add_sample(class_id, card_id, '编绳练样', '同名样结')
        page = browser.classroom(class_id)
        self.assertEqual(identifiers(page, 'data-queue-sample'), [first, second, third])
        self.assertEqual(identifiers(page, 'data-registration'), [1, 2, 3])
        for position, sample_id in enumerate((first, second, third), 1):
            detail = browser.sample(class_id, sample_id)
            row = detail.one('data-sample')
            self.assertEqual(row['data-card-id'], str(card_id))
            self.assertEqual(row['data-registration'], str(position))
            self.assertIn('编绳练样', detail.text)
            self.assertIn('同名样结', detail.text)
