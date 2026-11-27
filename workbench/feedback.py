from html import escape


_MESSAGES = {
    'invalid': '请核对办理内容',
    'not-found': '没有找到指定记录',
    'changed': '退回范围已改变，请按最新范围重新确认',
    'inactive': '该记录已撤，不能再办理',
    'withdrawn': '已办妥撤证',
    'failure': '办理失败，本次业务写入未提交',
}


def render_feedback(kind: str, detail: str = '') -> str:
    message = _MESSAGES[kind]
    explanation = f'<p>{escape(detail)}</p>' if detail else ''
    return (f'<aside class="notice" role="status" data-feedback="{kind}">'
            f'<strong>{message}</strong>{explanation}</aside>')


def render_not_found(detail: str) -> str:
    return '<h1>找不到此页面</h1>' + render_feedback('not-found', detail)


def render_document(content: str) -> str:
    return '''<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>青禾编绳课堂</title>
  <style>
    :root { color-scheme: light; --ink: #24372d; --green: #205842; --line: #cbd7cd; }
    * { box-sizing: border-box; }
    body { margin: 0; background: #f5f6ef; color: var(--ink); font: 1rem/1.55 system-ui, sans-serif; }
    header { background: var(--green); padding: .85rem max(1rem, calc((100% - 58rem)/2)); }
    header a { color: white; font-weight: 700; white-space: nowrap; }
    main { max-width: 60rem; margin: auto; padding: 1rem 1rem 3rem; }
    h1, h2 { line-height: 1.25; }
    section, article, .notice { background: white; border: 1px solid var(--line); border-radius: .6rem; padding: 1rem; margin: 1rem 0; }
    a { color: var(--green); text-underline-offset: .15em; }
    form { display: flex; flex-wrap: wrap; gap: .7rem; align-items: end; }
    label { display: grid; gap: .15rem; }
    label.choice { display: block; }
    input, select, button { font: inherit; padding: .4rem .6rem; }
    input, select, fieldset { border: 1px solid var(--line); border-radius: .35rem; min-width: 0; max-width: 100%; }
    fieldset { flex-basis: 100%; }
    button { color: white; background: var(--green); border: 1px solid var(--green); border-radius: .35rem; cursor: pointer; }
    li { margin-bottom: .55rem; }
    .records li { border-bottom: 1px solid var(--line); padding: .55rem 0; }
    .records form { margin-top: .35rem; }
    .notice { border-inline-start: .35rem solid var(--green); }
    table { border-collapse: collapse; width: 100%; }
    caption { text-align: left; font-weight: 700; }
    td, th { text-align: left; padding: .42rem; border-bottom: 1px solid var(--line); }
    .table-scroll { overflow-x: auto; }
    :focus-visible { outline: 3px solid #a05f24; outline-offset: 2px; }
  </style>
</head>
<body><header><a href="/">青禾编绳课堂</a></header><main>
''' + content + '</main></body></html>'
