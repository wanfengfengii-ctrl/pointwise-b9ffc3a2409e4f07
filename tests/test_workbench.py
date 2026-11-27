from tests.support import ClassroomTestCase, current_id, expect_status, identifiers


class WorkbenchTests(ClassroomTestCase):
    def test_v6_stale_page_requires_fresh_consent(self):
        browser = self.browser
        class_id, _, (sample,) = self.board('青线')
        direct = browser.observe(class_id, 'D', '整体验证', [sample])
        first_step = browser.observe(class_id, 'A', '走线', [sample])
        browser.observe(class_id, 'B', '收束', [sample])
        confirmation = current_id(browser.confirm(class_id, sample))
        original = browser.preview(class_id, sample, direct)
        self.assertEqual(identifiers(original, 'data-returned-confirmation'), [])
        self.assertEqual(identifiers(browser.withdraw(class_id, sample, first_step),
                                     'data-returned-confirmation'), [])
        review = browser.submit(original.form('withdraw'))
        self.assertEqual(review.status, 409)
        self.assertEqual(review.one('data-withdrawal')['data-withdrawal'], 'changed')
        self.assertEqual(identifiers(review, 'data-returned-confirmation'), [confirmation])
        self.assertEqual(current_id(browser.sample(class_id, sample)), confirmation)
        self.assertEqual(self.run.rows('SELECT withdrawn FROM observations WHERE id = ?', (direct,)), [(0,)])
        completed = expect_status(browser.submit(review.form('withdraw')), 200)
        self.assertEqual(identifiers(completed, 'data-returned-confirmation'), [confirmation])
        self.assertEqual(self.run.rows('SELECT withdrawn FROM observations WHERE id = ?', (direct,)), [(1,)])
        self.assertEqual(identifiers(browser.classroom(class_id), 'data-queue-sample'), [sample])

    def test_v6_same_count_different_confirmation_requires_fresh_consent(self):
        browser = self.browser
        class_id, _, (knot_k, knot_l) = self.board('青线', '灰线')
        a = browser.observe(class_id, 'A', '两件走线', [knot_k, knot_l])
        d_k = browser.observe(class_id, 'D', '青线直检', [knot_k])
        browser.observe(class_id, 'B', '青线收束', [knot_k])
        b_l = browser.observe(class_id, 'B', '灰线收束', [knot_l])
        c_k = current_id(browser.confirm(class_id, knot_k))
        c_l = current_id(browser.confirm(class_id, knot_l))
        old_page = browser.preview(class_id, knot_k, a)
        self.assertEqual(identifiers(old_page, 'data-returned-confirmation'), [c_l])
        self.assertEqual(identifiers(browser.withdraw(class_id, knot_l, b_l), 'data-returned-confirmation'), [c_l])
        self.assertEqual(identifiers(browser.withdraw(class_id, knot_k, d_k), 'data-returned-confirmation'), [])
        latest = browser.submit(old_page.form('withdraw'))
        self.assertEqual(latest.status, 409)
        self.assertEqual(latest.one('data-withdrawal')['data-withdrawal'], 'changed')
        self.assertEqual(identifiers(latest, 'data-returned-confirmation'), [c_k])
        self.assertEqual(current_id(browser.sample(class_id, knot_k)), c_k)
        self.assertEqual(self.run.rows('SELECT withdrawn FROM observations WHERE id = ?', (a,)), [(0,)])

    def test_v6_other_page_has_already_withdrawn_the_target(self):
        browser = self.browser
        class_id, _, (sample,) = self.board('青线')
        direct = browser.observe(class_id, 'D', '唯一整体验证', [sample])
        confirmation = current_id(browser.confirm(class_id, sample))
        old = browser.preview(class_id, sample, direct)
        another = browser.preview(class_id, sample, direct)
        self.assertNotEqual(old.form('withdraw').hidden, another.form('withdraw').hidden)
        expect_status(browser.submit(another.form('withdraw')), 200)
        refused = browser.submit(old.form('withdraw'))
        self.assertEqual(refused.status, 409)
        self.assertEqual(refused.one('data-withdrawal')['data-withdrawal'], 'inactive')
        self.assertFalse(refused.forms)
        self.assertEqual(self.run.rows('SELECT id, state, returned_by FROM confirmations'),
                         [(confirmation, 'returned', direct)])
        unavailable = browser.submit(
            browser.sample(class_id, sample).form('confirm'), follow=False,
        )
        self.assertEqual(unavailable.status, 422)
        self.assertEqual(self.run.rows('SELECT id, withdrawn FROM observations'), [(direct, 1)])
        inactive_preview = browser.request('POST', f'/classes/{class_id}/withdrawals/{direct}/preview')
        self.assertEqual(inactive_preview.status, 409)
        self.assertFalse(inactive_preview.forms)

    def test_preview_target_and_members_cannot_be_substituted(self):
        browser = self.browser
        class_id, _, (knot_k, knot_l) = self.board('青线', '灰线')
        direct_k = browser.observe(class_id, 'D', '仅青线', [knot_k])
        direct_l = browser.observe(class_id, 'D', '仅灰线', [knot_l])
        c_k = current_id(browser.confirm(class_id, knot_k))
        c_l = current_id(browser.confirm(class_id, knot_l))
        old = browser.preview(class_id, knot_k, direct_k).form('withdraw')
        self.assertEqual(browser.submit(old, confirmation_id=[c_l]).status, 422)
        wrong_target = f'/classes/{class_id}/withdrawals/{direct_l}/submit'
        self.assertEqual(browser.request('POST', wrong_target, old.hidden).status, 422)
        self.assertEqual(self.run.rows('SELECT id, withdrawn FROM observations ORDER BY id'),
                         [(direct_k, 0), (direct_l, 0)])
        self.assertEqual(current_id(browser.sample(class_id, knot_k)), c_k)
        self.assertEqual(current_id(browser.sample(class_id, knot_l)), c_l)

    def test_withdrawal_write_failure_does_not_leave_partial_effects(self):
        browser = self.browser
        class_id, _, (sample,) = self.board('青线')
        direct = browser.observe(class_id, 'D', '唯一整体验证', [sample])
        confirmation = current_id(browser.confirm(class_id, sample))
        form = browser.preview(class_id, sample, direct).form('withdraw')
        self.run.execute('''
            CREATE TRIGGER block_return AFTER UPDATE OF state ON confirmations
            WHEN NEW.state = 'returned'
            BEGIN SELECT RAISE(FAIL, 'cannot complete return'); END
        ''')
        self.assertEqual(browser.submit(form).status, 500)
        self.assertEqual(self.run.rows('SELECT id, withdrawn FROM observations'), [(direct, 0)])
        self.assertEqual(current_id(browser.sample(class_id, sample)), confirmation)
        self.run.execute('DROP TRIGGER block_return')
        self.assertEqual(identifiers(expect_status(browser.submit(form), 200), 'data-returned-confirmation'),
                         [confirmation])

    def test_v7_unrelated_observation_does_not_block_saved_page(self):
        browser = self.browser
        class_id, _, (knot_k, knot_l) = self.board('青线', '灰线')
        direct = browser.observe(class_id, 'D', '青线整体验证', [knot_k])
        c_k = current_id(browser.confirm(class_id, knot_k))
        preview = browser.preview(class_id, knot_k, direct)
        self.assertEqual(identifiers(preview, 'data-returned-confirmation'), [c_k])
        browser.observe(class_id, 'A', '灰线无关补记', [knot_l])
        browser = self.run.reopen()
        completed = expect_status(browser.submit(preview.form('withdraw')), 200)
        self.assertEqual(completed.one('data-withdrawal')['data-withdrawal'], 'withdrawn')
        self.assertEqual(identifiers(completed, 'data-returned-confirmation'), [c_k])
        self.assertEqual(self.run.rows('SELECT withdrawn FROM observations WHERE id = ?', (direct,)), [(1,)])
        self.assertEqual(identifiers(browser.classroom(class_id), 'data-queue-sample'), [knot_k, knot_l])
