# 周六班撤证核对

从首页开班和发卡，经班级页接收样结，再从样结详情办理观察、确认和撤证。表单路径、成功状态和重审规则见 README.md。

- 周六样例见 examples/saturday.json。选 K 页的共享直检 d1。K 在确认前还有两项分步，L 当时只靠 d1。K 后补的 d2 应保持有效，结课复领应只列 K 和它的原确认号。
- 分步补记对照先给 K 和 L 登记共享直检。K 在确认前补齐两项分步，L 在确认后才补齐。撤共享直检后，K 保留，L 回待复核。
- 旧页对照先预览撤共用走线，当时只会退回 K。另一页撤掉 K 的收束并确认 L 后，用原页提交。网页应保留共用走线并显示 L 的确认号，等助教重新确认。

在项目根目录运行 `python3 -B incident.py`，一次核对三种办理结果。也可加参数 `saturday`、`basis` 或 `stale` 单独核对。脚本从页面取得真实表单，显式比对状态与名单。发现不符时以非零退出。全套回归用 `python3 -B check_project.py`，周六班演示用 `python3 -B -m examples.demo`。

浏览器运行清单为 `.pointwise-runtime.json`。它以 argv 数组提供 `start`、`verify` 和 `demo`，`setup` 列出启动前命令。启动时运行器传入 `POINTWISE_HOST` 和 `POINTWISE_PORT`，首页 `/` 可打开即就绪。手动启动方式见 README.md。
