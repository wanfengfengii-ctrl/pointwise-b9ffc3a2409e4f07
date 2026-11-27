from tests.support import ClassroomTestCase, current_id, expect_status, identifiers, receipt_entries, saturday_class


class ReviewTests(ClassroomTestCase):
    def test_v3_single_step_does_not_confirm(self):
        class_id, _, (sample,) = self.board('青线')
        self.browser.observe(class_id, 'A', '只完成走线', [sample])
        result = self.browser.confirm(class_id, sample)
        self.assertEqual(result.status, 422)
        self.assertIn('当前观察未形成完整路径', result.text)
        self.assertEqual(self.run.rows('SELECT id FROM confirmations'), [])
        self.assertEqual(identifiers(self.browser.classroom(class_id), 'data-queue-sample'), [sample])

    def test_v3_empty_evidence_has_no_confirmation(self):
        class_id, _, (sample,) = self.board('青线')
        self.assertEqual(self.browser.confirm(class_id, sample).status, 422)
        detail = self.browser.sample(class_id, sample).one('data-sample')
        self.assertEqual(detail['data-confirmation'], '')
        self.assertEqual(detail['data-status'], 'pending')
        self.assertEqual(self.run.rows('SELECT id FROM confirmations'), [])

    def test_v3_scoped_steps_confirm_only_the_observed_sample(self):
        class_id, _, (knot_k, knot_l) = self.board('青线', '灰线')
        shared = self.browser.observe(class_id, 'A', '同板走线', [knot_k, knot_l])
        b_k = self.browser.observe(class_id, 'B', '仅青线收束', [knot_k])
        confirmed = current_id(self.browser.confirm(class_id, knot_k))
        self.assertEqual(self.browser.confirm(class_id, knot_l).status, 422)
        self.assertEqual(identifiers(self.browser.sample(class_id, knot_k), 'data-observation'), [shared, b_k])
        self.assertEqual(identifiers(self.browser.sample(class_id, knot_l), 'data-observation'), [shared])
        self.assertEqual(receipt_entries(expect_status(self.browser.seal(class_id), 201)), [[knot_k, confirmed]])

    def test_v3_invalid_scope_rejects_the_whole_record(self):
        browser = self.browser
        class_id, first_card, (knot_k,) = self.board('青线')
        other_card = browser.publish(knot_type='平结')
        other_board = browser.add_sample(class_id, other_card, '同桌', '异板样结')
        other_class = browser.open_class('隔壁班')
        outside = browser.add_sample(other_class, first_card, '隔壁班练样', '灰线')
        form = browser.sample(class_id, knot_k).form('observe')
        for bad_target in (other_board, outside):
            with self.subTest(bad_target=bad_target):
                response = browser.submit(form, item='D', label='混入的校验', sample_id=[knot_k, bad_target])
                self.assertEqual(response.status, 422)
                self.assertEqual(self.run.rows('SELECT id FROM observations'), [])
                self.assertEqual(self.run.rows('SELECT sample_id FROM observation_samples'), [])
        self.assertEqual(identifiers(browser.sample(class_id, knot_k), 'data-observation'), [])

    def test_v4_shared_record_with_alternative(self):
        browser = self.browser
        fixture, class_id, samples, records, confirmations = saturday_class(browser)
        knot_k, knot_l = samples['K'], samples['L']
        d1, d2 = records['d1'], records['d2']
        preview = browser.preview(class_id, samples[fixture['withdraw_from']], records[fixture['withdraw_record']])
        self.assertEqual(preview.one('data-withdrawal')['data-target'], str(d1))
        self.assertEqual(identifiers(preview, 'data-returned-confirmation'), [confirmations['L']])
        completed = expect_status(browser.submit(preview.form('withdraw')), 200)
        self.assertEqual(completed.one('data-withdrawal')['data-withdrawal'], 'withdrawn')
        self.assertEqual(identifiers(completed, 'data-returned-sample'), [knot_l])
        page_k = browser.sample(class_id, knot_k)
        self.assertEqual(current_id(page_k), confirmations['K'])
        states = {int(row['data-observation']): row['data-state'] for row in page_k.records('data-observation')}
        self.assertEqual([states[d1], states[d2]], ['withdrawn', 'active'])
        self.assertEqual(browser.sample(class_id, knot_l).one('data-sample')['data-status'], 'pending')
        self.assertEqual(identifiers(browser.classroom(class_id), 'data-queue-sample'), [knot_l])
        self.assertEqual(receipt_entries(expect_status(browser.seal(class_id), 201)), [[knot_k, confirmations['K']]])

    def _direct_alternatives(self):
        class_id, _, (knot_k, knot_l) = self.board('青线', '灰线')
        shared = self.browser.observe(class_id, 'D', '共享的早一条', [knot_k, knot_l])
        separate = self.browser.observe(class_id, 'D', '只支持青线的晚一条', [knot_k])
        confirmation_k = current_id(self.browser.confirm(class_id, knot_k))
        confirmation_l = current_id(self.browser.confirm(class_id, knot_l))
        return class_id, knot_k, knot_l, shared, separate, confirmation_k, confirmation_l

    def test_v4_duplicate_direct_records_have_distinct_actions(self):
        class_id, knot_k, _, shared, separate, _, _ = self._direct_alternatives()
        page = self.browser.sample(class_id, knot_k)
        first_action = page.form('preview', shared)
        second_action = page.form('preview', separate)
        self.assertNotEqual(first_action.action, second_action.action)
        first_preview = expect_status(self.browser.submit(first_action), 200)
        second_preview = expect_status(self.browser.submit(second_action), 200)
        self.assertEqual(int(first_preview.one('data-withdrawal')['data-target']), shared)
        self.assertEqual(int(second_preview.one('data-withdrawal')['data-target']), separate)
        expect_status(self.browser.submit(first_preview.form('withdraw')), 200)
        after = self.browser.sample(class_id, knot_k)
        self.assertEqual([(int(row['data-observation']), row['data-state'])
                          for row in after.records('data-observation')],
                         [(shared, 'withdrawn'), (separate, 'active')])

    def test_v4_same_item_alternatives_survive_one_withdrawal(self):
        class_id, knot_k, knot_l, shared, separate, confirmation_k, confirmation_l = self._direct_alternatives()
        result = self.browser.withdraw(class_id, knot_k, shared)
        self.assertEqual(identifiers(result, 'data-returned-confirmation'), [confirmation_l])
        self.assertEqual(current_id(self.browser.sample(class_id, knot_k)), confirmation_k)
        self.assertEqual(self.browser.sample(class_id, knot_l).one('data-sample')['data-status'], 'pending')
        result = self.browser.withdraw(class_id, knot_k, separate)
        self.assertEqual(identifiers(result, 'data-returned-confirmation'), [confirmation_k])
        self.assertEqual(identifiers(self.browser.classroom(class_id), 'data-queue-sample'), [knot_k, knot_l])

    def test_v5_late_steps_support_only_a_new_confirmation(self):
        browser = self.browser
        class_id, _, (sample,) = self.board('青线')
        direct = browser.observe(class_id, 'D', '初次整体验证', [sample])
        browser.observe(class_id, 'A', '已有走线但缺收束', [sample])
        first = current_id(browser.confirm(class_id, sample))
        browser.observe(class_id, 'B', '确认后追加的收束', [sample])
        self.assertEqual(current_id(browser.confirm(class_id, sample)), first)
        result = browser.withdraw(class_id, sample, direct)
        self.assertEqual(identifiers(result, 'data-returned-confirmation'), [first])
        self.assertEqual(browser.sample(class_id, sample).one('data-sample')['data-status'], 'pending')
        self.assertEqual(identifiers(browser.classroom(class_id), 'data-queue-sample'), [sample])
        second = current_id(browser.confirm(class_id, sample))
        self.assertNotEqual(first, second)
        self.assertEqual(self.run.rows('SELECT id, state, returned_by FROM confirmations ORDER BY id'),
                         [(first, 'returned', direct), (second, 'eligible', None)])
        self.assertEqual(receipt_entries(expect_status(browser.seal(class_id), 201)), [[sample, second]])
