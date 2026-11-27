from tests.support import ClassroomTestCase, EXAMPLES, current_id, expect_status, receipt_entries


class CloseoutTests(ClassroomTestCase):
    def _confirmed_sample(self):
        class_id, card_id, (sample,) = self.board('青线')
        direct = self.browser.observe(class_id, 'D', '老师见证整体', [sample])
        confirmation = current_id(self.browser.confirm(class_id, sample))
        return class_id, card_id, sample, direct, confirmation

    def test_v8_sealed_edition_survives_withdrawal_and_reopen(self):
        class_id, card_id, sample, direct, confirmation = self._confirmed_sample()
        original = expect_status(self.browser.seal(class_id), 201)
        edition = original.number('data-edition')
        self.assertEqual(receipt_entries(original), [[sample, confirmation]])
        self.assertEqual(original.one('data-receipt-sample')['data-card-id'], str(card_id))
        self.assertIn('青线', original.text)
        self.assertIn('编绳练样', original.text)
        self.browser.withdraw(class_id, sample, direct)
        browser = self.run.reopen()
        old = expect_status(browser.get(f'/editions/{edition}'), 200)
        self.assertEqual(old.text, original.text)
        self.assertEqual(receipt_entries(old), [[sample, confirmation]])
        new = expect_status(browser.seal(class_id), 201)
        self.assertNotEqual(new.number('data-edition'), edition)
        self.assertEqual(receipt_entries(new), [])

    def test_v8_registration_order_precedes_confirmation_order(self):
        class_id, _, (first, second) = self.board('青线', '灰线')
        self.browser.observe(class_id, 'D', '同板实物均通过', [first, second])
        c_second = current_id(self.browser.confirm(class_id, second))
        c_first = current_id(self.browser.confirm(class_id, first))
        self.assertLess(c_second, c_first)
        receipt = expect_status(self.browser.seal(class_id), 201)
        self.assertEqual(receipt_entries(receipt), [[first, c_first], [second, c_second]])
        self.assertEqual([int(row['data-registration']) for row in receipt.records('data-receipt-sample')], [1, 2])

    def test_v8_new_edition_uses_reconfirmation_and_old_edition_keeps_source(self):
        class_id, _, sample, direct, old_confirmation = self._confirmed_sample()
        old = expect_status(self.browser.seal(class_id), 201)
        self.browser.withdraw(class_id, sample, direct)
        self.browser.observe(class_id, 'A', '重新走线复核', [sample])
        self.browser.observe(class_id, 'B', '重新收束复核', [sample])
        new_confirmation = current_id(self.browser.confirm(class_id, sample))
        self.assertNotEqual(new_confirmation, old_confirmation)
        new = expect_status(self.browser.seal(class_id), 201)
        self.assertEqual(receipt_entries(new), [[sample, new_confirmation]])
        repeated = expect_status(self.browser.get(f'/editions/{old.number("data-edition")}'), 200)
        self.assertEqual(receipt_entries(repeated), [[sample, old_confirmation]])

    def test_v8_empty_class_seals_an_empty_roster(self):
        class_id = self.browser.open_class('尚未送样的班次')
        sealed = expect_status(self.browser.seal(class_id), 201)
        self.assertEqual(receipt_entries(sealed), [])
        edition = sealed.number('data-edition')
        recalled = expect_status(self.browser.get(f'/editions/{edition}'), 200)
        self.assertEqual(recalled.text, sealed.text)
        self.assertIn('封存名单为空', recalled.text)

    def test_v8_legacy_receipt_keeps_order_sources_and_original_snapshot(self):
        class_id = self.browser.open_class('当前班名')
        fixture = (EXAMPLES / 'legacy_edition.json').read_text(encoding='utf-8')
        edition = 17
        self.run.execute('INSERT INTO editions(id, class_id, format_version, snapshot) VALUES (?, ?, 1, ?)',
                         (edition, class_id, fixture))
        browser = self.run.reopen()
        pick_up = browser.get('/').form('receipt')
        old = expect_status(browser.submit(pick_up, id=edition), 200)
        self.assertEqual(old.one('data-edition')['data-format'], '1')
        self.assertIn('青禾社区上期编绳班', old.text)
        self.assertIn('青白样结', old.text)
        self.assertEqual(receipt_entries(old), [[31, 86], [38, 81]])
        self.assertEqual([int(row['data-registration']) for row in old.records('data-receipt-sample')], [2, 8])
        self.assertEqual(self.run.rows('SELECT snapshot FROM editions WHERE id = ?', (edition,)), [(fixture,)])
        self.assertEqual(browser.get('/editions/99').status, 404)

    def test_v8_save_failure_rolls_back_the_new_edition(self):
        class_id, _, sample, _, confirmation = self._confirmed_sample()
        old = expect_status(self.browser.seal(class_id), 201)
        self.run.execute('''
            CREATE TRIGGER block_sealing AFTER INSERT ON editions
            BEGIN SELECT RAISE(FAIL, 'cannot complete edition'); END
        ''')
        failed = self.browser.seal(class_id)
        self.assertEqual(failed.status, 500)
        self.assertEqual(failed.records('data-edition'), [])
        self.assertEqual(self.run.rows('SELECT id FROM editions'), [(old.number('data-edition'),)])
        self.assertEqual(receipt_entries(expect_status(self.browser.get('/editions/1'), 200)), [[sample, confirmation]])
        self.assertEqual(self.browser.get('/editions/2').status, 404)

    def test_v8_unknown_class_cannot_seal(self):
        self.browser.open_class()
        response = self.browser.request('POST', '/classes/99/seal')
        self.assertEqual(response.status, 404)
        self.assertEqual(self.run.rows('SELECT id FROM editions'), [])
