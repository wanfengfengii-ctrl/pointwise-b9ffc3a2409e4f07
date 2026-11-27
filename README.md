# 青禾编绳课堂

老师在浏览器开班、发布当天的示范卡，学员按卡登记带名称的实物练样。助教从待办逐件核对实物，登记直接观察或分步观察，办理确认及逐条撤证。课末老师封存可交验实物的名单，之后凭结课号复领。

## 运行

使用 Python 3.11 标准库与 SQLite。在项目根目录运行以下命令，再在浏览器打开 `http://127.0.0.1:8000/`。

```sh
python3 -B -m workbench.http --db classroom.sqlite3 --port 8000
```

应用仅监听本机回环地址。首次启动创建缺失的表和索引，重新启动继续使用原数据。`examples/saturday.json` 是演示输入，正常启动不加载它。`examples/legacy_edition.json` 是可按原号读取的旧格式样例。

```sh
python3 -B check_project.py
python3 -B -m examples.demo
```

第一条命令通过平台提供的标准入口运行完整回归。演示使用临时数据库和真实本机 HTTP，结束后清理运行数据。它输出样例的逐条撤证结果和实际复领清单。

## 办理规则

1. 老师录入班名，在首页选择已知校验项发布示范卡。直接校验一项即可构成完整路径，分步路径需两项同时成立。两项分步须不同。发布号固定校验口径，失败的稿件不会产生卡号。
2. 学员在班级页面选择发布卡，填写练样名和样结名。每件实物独立登记，名称可以相同。待办和下一件按班内登记顺序读取，浏览不占用待办。
3. 助教在样结详情选择校验项、填写记录名称并勾选实际观察的样结。一条记录可覆盖同班、同发布卡的多件实物。同项多条记录分别有效。任一目标不适用时拒绝整条登记。
4. 确认需要至少一条完整路径。确认号带有当时全部完整依据及逐条记录身份。重复确认返回同一现行号。助教在原确认退回后，可用当前完整依据主动办理新确认。
5. 助教从具体记录所在行打开撤证预览。页面列出实际将退回的确认号和样结。提交时系统重新计算原确认依据，范围一致才撤下并退回。范围改动时，网页保留原目标并展示新范围，等待再次确认。目标已撤时显示不可办理。晚登记的记录不会支撑旧确认。退回的样结重新进入原登记顺序的待办。
6. 老师在班级页封存。名单只含现行可交验的样结，按登记顺序固定身份、名称、卡号及实际确认号。有效空班可封存空清单。复领读取原件，旧件格式与顺序保持原样。

## HTTP 表单

写请求使用 UTF-8 `application/x-www-form-urlencoded`。`C`、`S`、`O`、`E` 分别表示班次号、样结号、记录号和结课号。重复的 `sample_id` 和 `confirmation_id` 字段分别表示观察目标集合和预览所见范围。缺少 `confirmation_id` 表示空范围。

| 方法及路径 | 输入或结果 |
| --- | --- |
| `GET /` | 开班、发卡入口及已登记的班次和卡 |
| `POST /classes` | `name`，跳转到班级页 |
| `POST /cards` | `knot_type`、`direct`、`step_a`、`step_b`，跳转到卡页 |
| `GET /cards/{id}` | 已发布的示范卡 |
| `GET /classes/C` | 接样表单、有序待办、结课入口 |
| `GET /classes/C/next` | 跳转到待办首项，空待办返回班级页 |
| `POST /classes/C/samples` | `card_id`、`practice_name`、`knot_name`，跳转到样结详情 |
| `GET /classes/C/samples/S` | 原卡、逐条记录、当前状态和办理表单 |
| `POST /classes/C/observations` | `item`、`label`、一个或多个 `sample_id`，返回记录号及适用样结 |
| `POST /classes/C/samples/S/confirm` | `sample_id` 与路径一致，跳转到确认后的状态页 |
| `POST /classes/C/withdrawals/O/preview` | 预览这一条记录的撤证影响 |
| `POST /classes/C/withdrawals/O/submit` | 提交原页的 `preview_id` 及所见 `confirmation_id` 集合 |
| `POST /classes/C/seal` | 返回新的固定结课件及其编号 |
| `GET /editions/E` | 复领指定编号的原快照 |

跳转使用 303。观察登记和结课封存使用 201。输入不合法、依据不完整或预览上下文不匹配使用 422，找不到指定对象使用 404，需重审或目标已撤使用 409。数据库失败返回 500，未成功提交的写事务回滚。名字去除首尾空白后须为 1 至 120 字符。

## Python 接口和数据口径

`workbench.storage` 提供 `open_database`、`initialize_database`、`read_transaction` 和 `write_transaction`。直接组合公开领域接口时，读视图放在同一读事务中，确认、撤证及封存等写操作由调用方包在 `write_transaction` 中。HTTP 入口已经提供这些边界。

`lesson.publish.publish_card`、`practice.submission.submit_sample`、`review.observations.register_observation` 和 `review.confirmations.confirm_sample` 办理写入。`review.withdrawal.find_withdrawal_impact` 返回目标记录及将退回的确认，`review.withdrawal.withdraw_observation` 在预期集合相符时办理。`closeout.seal.seal_class` 从同一事务视图生成快照，`closeout.receipt.read_edition` 按号读取。编号和班内登记顺序使用整数。依据计算只比较身份和组是否非空，预览比较确认号集合，页面和新件按样结登记顺序显示。当前结课件存为格式 2，格式 1 合法旧件保留原快照及行顺序。
