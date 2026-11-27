import json

from tests.support import expect_status, identifiers, live_classroom, receipt_entries, saturday_class


def main() -> None:
    with live_classroom() as run:
        browser = run.browser
        fixture, class_id, samples, records, confirmations = saturday_class(browser)
        selected_sample = samples[fixture['withdraw_from']]
        selected_record = records[fixture['withdraw_record']]
        preview = browser.preview(class_id, selected_sample, selected_record)
        result = expect_status(browser.submit(preview.form('withdraw')), 200)
        current_k = browser.sample(class_id, samples['K'])
        current_l = browser.sample(class_id, samples['L'])
        states = {int(row['data-observation']): row['data-state']
                  for row in current_k.records('data-observation')}
        actual = {
            'withdrawn_record': int(result.one('data-withdrawal')['data-target']),
            'operation': result.one('data-withdrawal')['data-withdrawal'],
            'preview_returns': identifiers(preview, 'data-returned-confirmation'),
            'actual_returns': identifiers(result, 'data-returned-confirmation'),
            'K': current_k.one('data-sample')['data-status'],
            'L': current_l.one('data-sample')['data-status'],
            'd1': states[records['d1']],
            'd2': states[records['d2']],
        }
        expected = {
            'withdrawn_record': records['d1'], 'operation': 'withdrawn',
            'preview_returns': [confirmations['L']], 'actual_returns': [confirmations['L']],
            'K': 'eligible', 'L': 'pending', 'd1': 'withdrawn', 'd2': 'active',
        }
        if actual != expected:
            raise AssertionError(f'撤证结果不符\n预期 {expected}\n实际 {actual}')
        edition = expect_status(browser.seal(class_id), 201).number('data-edition')
        receipt = expect_status(browser.get(f'/editions/{edition}'), 200)
        actual_receipt = receipt_entries(receipt)
        expected_receipt = [[samples['K'], confirmations['K']]]
        if actual_receipt != expected_receipt:
            raise AssertionError(f'结课清单不符\n预期 {expected_receipt}\n实际 {actual_receipt}')
        evidence = {
            'case_id': 'v4',
            'input': {'classroom': fixture, 'sample_ids': samples,
                      'record_ids': records, 'confirmation_ids': confirmations},
            'expected': expected,
            'actual': actual,
            'downstream_expected': expected_receipt,
            'downstream_actual': actual_receipt,
            'code_paths': ['review/qualification.py', 'review/basis.py', 'review/withdrawal.py',
                           'workbench/review_forms.py', 'workbench/withdraw_page.py',
                           'closeout/eligibility.py', 'closeout/seal.py', 'closeout/receipt.py'],
            'oracle': '手算 K 原有 d1 或 aK 与 bK，L 只有 d1。撤 d1 仅退回 L，复领只含 K 的原确认。',
        }
        print('POINTWISE_SCENARIO ' + json.dumps(evidence, ensure_ascii=False, separators=(',', ':')))


if __name__ == '__main__':
    main()
