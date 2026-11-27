"""从课堂表单办理撤证，核对所见影响、当前资格和结课复领。"""
import argparse
import json

from tests.support import current_id, expect_status, identifiers, live_classroom, receipt_entries, saturday_class


def observation_states(page):
    return {int(row['data-observation']): row['data-state']
            for row in page.records('data-observation')}


def sample_state(browser, class_id, sample):
    state = browser.sample(class_id, sample).one('data-sample')
    confirmation = state['data-confirmation']
    return [state['data-status'], int(confirmation) if confirmation else None]


def seal_and_collect(browser, class_id):
    edition = expect_status(browser.seal(class_id), 201).number('data-edition')
    return receipt_entries(expect_status(browser.get(f'/editions/{edition}'), 200))


def saturday(run):
    browser = run.browser
    case, class_id, samples, records, confirmations = saturday_class(browser)
    knot_k, knot_l = samples['K'], samples['L']
    d1, d2 = records['d1'], records['d2']
    preview = browser.preview(class_id, samples[case['withdraw_from']], records[case['withdraw_record']])
    result = expect_status(browser.submit(preview.form('withdraw')), 200)
    observations = observation_states(browser.sample(class_id, knot_k))
    actual = {
        'preview_target': int(preview.one('data-withdrawal')['data-target']),
        'preview_returns': identifiers(preview, 'data-returned-confirmation'),
        'withdrawn_target': int(result.one('data-withdrawal')['data-target']),
        'returned': identifiers(result, 'data-returned-confirmation'),
        'observations': [observations[d1], observations[d2]],
        'K': sample_state(browser, class_id, knot_k),
        'L': sample_state(browser, class_id, knot_l),
        'queue': identifiers(browser.classroom(class_id), 'data-queue-sample'),
        'receipt': seal_and_collect(browser, class_id),
    }
    expected = {
        'preview_target': d1, 'preview_returns': [confirmations['L']],
        'withdrawn_target': d1, 'returned': [confirmations['L']],
        'observations': ['withdrawn', 'active'], 'K': ['eligible', confirmations['K']],
        'L': ['pending', None], 'queue': [knot_l], 'receipt': [[knot_k, confirmations['K']]],
    }
    return actual, expected


def two_samples(browser):
    class_id = browser.open_class('撤证核对班')
    card = browser.publish()
    knot_k = browser.add_sample(class_id, card, '青线练样', 'K')
    knot_l = browser.add_sample(class_id, card, '灰线练样', 'L')
    return class_id, knot_k, knot_l


def basis_timing(run):
    browser = run.browser
    class_id, knot_k, knot_l = two_samples(browser)
    direct = browser.observe(class_id, 'D', '同板直检', [knot_k, knot_l])
    browser.observe(class_id, 'A', '青线走线', [knot_k])
    browser.observe(class_id, 'B', '青线收束', [knot_k])
    c_k = current_id(browser.confirm(class_id, knot_k))
    c_l = current_id(browser.confirm(class_id, knot_l))
    browser.observe(class_id, 'A', '灰线后补走线', [knot_l])
    browser.observe(class_id, 'B', '灰线后补收束', [knot_l])
    result = browser.withdraw(class_id, knot_k, direct)
    actual = [identifiers(result, 'data-returned-confirmation'),
              sample_state(browser, class_id, knot_k), sample_state(browser, class_id, knot_l)]
    return actual, [[c_l], ['eligible', c_k], ['pending', None]]


def stale_page(run):
    browser = run.browser
    class_id, knot_k, knot_l = two_samples(browser)
    shared = browser.observe(class_id, 'A', '共用走线', [knot_k, knot_l])
    step_k = browser.observe(class_id, 'B', '青线收束', [knot_k])
    browser.observe(class_id, 'B', '灰线收束', [knot_l])
    c_k = current_id(browser.confirm(class_id, knot_k))
    preview = browser.preview(class_id, knot_k, shared)
    seen = identifiers(preview, 'data-returned-confirmation')
    form = preview.form('withdraw')
    browser.withdraw(class_id, knot_k, step_k)
    c_l = current_id(browser.confirm(class_id, knot_l))
    browser = run.reopen()
    result = browser.submit(form)
    if result.status not in (200, 409):
        raise AssertionError(f'旧页提交无法核对，HTTP {result.status}')
    actual = [seen, result.status, result.one('data-withdrawal')['data-withdrawal'],
              identifiers(result, 'data-returned-confirmation'),
              observation_states(browser.sample(class_id, knot_l))[shared],
              sample_state(browser, class_id, knot_l)]
    return actual, [[c_k], 409, 'changed', [c_l], 'active', ['eligible', c_l]]


CASES = {'saturday': saturday, 'basis': basis_timing, 'stale': stale_page}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('case', nargs='?', default='all', choices=('all', *CASES))
    selected = parser.parse_args().case
    results = {}
    for name in (CASES if selected == 'all' else (selected,)):
        with live_classroom() as run:
            actual, expected = CASES[name](run)
        results[name] = {'actual': actual, 'expected': expected}
    failed = any(row['actual'] != row['expected'] for row in results.values())
    marker = 'QINGHE_WITHDRAWAL_MISMATCH' if failed else 'QINGHE_WITHDRAWAL_OK'
    print(marker, json.dumps(results, ensure_ascii=False, sort_keys=True))
    return int(failed)


if __name__ == '__main__':
    raise SystemExit(main())
