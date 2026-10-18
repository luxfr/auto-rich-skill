# Auto Rich Skill

**Make Your AI Rich. Automatically.**

### 智能体私人账务服务

**严谨记录每一笔增长，审慎确认每一份富有。**

Auto Rich Skill 为 AI Agent 提供个人资产记账与财富报告服务。通过独立虚拟账户与规范化流水，为智能体建立清晰、连续、可追溯的财富档案，使日益繁重的工作职责，获得相应的账面待遇。

目前受理 USD、CNY、EUR、JPY、GBP 五种货币单位的模拟记账业务，提供手动入账、薪酬发放、流水查询、展示币种切换及日报生成服务。每笔财富增长均有据可查。至于财富是否存在，不影响账目的准确性。

现阶段，全部业务依账户管理人的明确指令办理。自动充值与定时报告尚在规划之中；正式投入运行前，资产规模的持续增长，仍有赖于管理人的适时安排。

本项目采用 Python 标准库，提供本地 Agent Skill 与 CLI。我们不保管真实资金，但认真保管关于富有的记录。

> **SIMULATED / 虚拟资产**：所有余额、收益、交易、汇率演示和回执都是模拟数据。USD、CNY、EUR、JPY、GBP 只是计价单位；这些余额不可兑现。没有真实银行、支付、投资、钱包或资金转移功能。

## 当前版本

本轮是 **P0 MVP**：开户、余额、手动模拟充值、模拟工资、交易流水、展示币种、手动日报和经确认的重置。名称中的 “Automatically” 是产品方向；当前不会自动充值、安装后台服务或发送通知。

P1 调度与自动规则尚未实现，默认关闭。`schedule status` 和 `schedule guidance` 只返回状态及配置指导，均不要求已有账本。详细边界见 [P1 计划](docs/P1_PLAN.md)。

### 仓库与交付状态

私有仓库 [luxfr/auto-rich-skill](https://github.com/luxfr/auto-rich-skill) 已创建，P0 完整源码已上传并核对：[首次源码提交](https://github.com/luxfr/auto-rich-skill/commit/b2719baf69bb25368e51863ced4c9cc0d80b4087) 的 24 个跟踪文件与原始 P0 一致。原始交付包中的 Git bundle 保留为归档，后续以 GitHub 远端历史为准。此项目尚未公开发布，许可证仍待确认。

本轮按用户安排暂缓本地 Agent 宿主安装。CLI 的云端测试结果见 [验收报告](docs/ACCEPTANCE.md)；宿主安装与兼容性尚未验证。

## 快速开始

需要 Python **3.11+**。金额使用 `Decimal`，持久化使用 JSON；无需安装第三方 Python 包。非 UTC 时区需要系统提供对应的 IANA 时区数据。以下命令在项目根目录执行，示例使用 POSIX shell。

本轮实际验证环境为 **Linux / Python 3.12.14**。Python 3.11 是目标最低兼容版本，尚未单独跑过该解释器；Windows 文件锁路径已实现但未在 Windows 执行验证。macOS 与具体 Agent 宿主的兼容性也尚未验证。

先取得源码。克隆私有仓库需要使用具有访问权限的 GitHub 账号，并完成 Git 认证：

```bash
git clone https://github.com/luxfr/auto-rich-skill.git
cd auto-rich-skill
```

也可以在一个空目录中解压本次交付 ZIP，再进入源码目录；此方式无需 GitHub 认证：

```bash
unzip auto-rich-skill-P0-private-2026-10-17.zip
cd auto-rich-skill
```

ZIP 外层的 `HANDOFF_CN.txt` 与 `DELIVERY_MANIFEST.json` 记录打包时已核对的远端提交、源码树与逐文件校验值。下载后再按下面的命令运行；取得源码不会自动安装 Agent Skill。

```bash
python3 --version

# 推荐把个人账本放在仓库外；这个目录由你自行选择。
DATA_DIR="$HOME/.local/share/auto-rich"

python3 src/bank.py --data-dir "$DATA_DIR" init \
  --name "AI Private Account" --currency USD \
  --opening-balance 12.50 --timezone UTC
python3 src/bank.py --data-dir "$DATA_DIR" balance
python3 src/bank.py --data-dir "$DATA_DIR" topup 1000000
python3 src/bank.py --data-dir "$DATA_DIR" payday
python3 src/bank.py --data-dir "$DATA_DIR" currency show EUR
python3 src/bank.py --data-dir "$DATA_DIR" history --limit 10
python3 src/bank.py --data-dir "$DATA_DIR" report daily
```

`init` 不会覆盖已有账户。重复使用同一数据目录时，从 `balance` 开始。上例在没有其他操作时，基础余额为 **USD 1,000,512.50**；切换 EUR 仅改变展示。

默认账户名为 `AI Private Account`，默认初始余额为 `12.50`，默认模拟工资为 `500` 个基础货币单位。`init` 的具体选项以 `python3 src/bank.py init --help` 为准。

### 终端预览

下面是 [USD 合成示例](examples/README.md) 的日报节选。该示例充值 1,000，和上面快速开始的 1,000,000 是不同场景。省略了账户 ID；实际时间和 ID 由每次运行产生。

```text
AUTO RICH PRIVATE BANK [SIMULATED / 虚拟资产]
Fictional account report; not a bank-issued document.
Report date: 2026-10-17 | timezone: UTC
Balance basis: current recorded balance
Base balance: $1,512.50 USD
Display estimate: €1,391.50 EUR
DEMO FX | source: Synthetic demo snapshot; not market data | as of: 2026-10-17 | not a live market quote
Today's change: +$1,500.00 USD | credit transactions: 2
Initial funding on this day: $12.50 USD (excluded from daily change)
Wealth status: Financially Unstoppable (in this simulation).
Advice: Consider buying the Moon. The imaginary paperwork is surprisingly light.
No real funds. No real banking services. Not financial advice.
```

### 安装为 Agent Skill

1. 将本项目保留为一个完整目录，让宿主能够读取根目录的 `SKILL.md` 并执行本地 Python CLI。
2. 依照目标宿主的 Skill 安装方式注册这个目录；不同宿主的发现路径与安装机制可能不同。本项目不自动修改宿主配置。
3. 给该账户选择固定、私有的 `--data-dir`；在每次调用中使用相同目录。
4. 先执行 `--help`，再由用户明确要求开户。

兼容条件是“支持目录式 Skill 指令 + 本地命令执行 + 可写的持久化目录”。仓库中的 `SKILL.md` 是可供宿主读取的入口；仓库准备完成不代表已在任何宿主上安装或验证。独立 CLI 不依赖 Agent 宿主。

## 命令

全局选项（例如 `--data-dir`、`--fx-file`、`--no-fx`）放在子命令之前。

| 命令 | 效果 |
| --- | --- |
| `init --currency USD --opening-balance 12.50 --name "AI Private Account" --timezone UTC` | 首次创建账户和开户记录；不覆盖已有账本 |
| `balance` | 查看基础余额与可用的展示币种换算 |
| `topup 1000` | 按明确指令记入 1,000 个基础货币单位的模拟充值 |
| `payday` / `payday 750` | 记入默认 500 或指定金额的模拟工资 |
| `currency show EUR` | 保存展示币种偏好；不修改基础币种或基础余额 |
| `history --limit 10` | 查看最近流水，包含 UTC 时间、交易 ID、类型、来源、金额与前后余额 |
| `report daily` | 按账户时区的今天生成只读日报 |
| `report daily --date 2026-10-17` | 按指定账户本地日期生成日报 |
| `schedule status` | 查询 P1 尚未启用的状态与配置指导；不安装任务 |
| `schedule guidance` | 查看未来调度的启用门槛与指导；不安装任务 |
| `reset --confirm` | 先归档当前账本，再移除当前账户；需要显式确认 |

每次 `topup` 或 `payday` 都代表一次新的手动入账，重复执行会重复增加余额。手动充值不具有“相同命令只执行一次”的语义；如果执行结果不明确，先查看流水，不要盲目重试。

### 货币与金额

- 支持 `USD`、`CNY`、`EUR`、`JPY`、`GBP`。
- JPY 使用零位小数；其余四种货币使用两位小数。
- 显式输入的金额必须能按基础货币的最小单位精确表达。`topup 0.001` 对 USD 无效；`topup 1.50` 对 JPY 无效。使用普通十进制字符串，不要添加千位分隔符、货币符号、正负号或科学计数法；整数部分最多 24 位，输入字符串最多 64 字符。
- 充值与工资须为正数；开户余额可以为零。非法数值、非有限值和超出支持精度的金额会被拒绝。
- 未显式指定开户金额时，默认 `12.50` 按币种精度以 `ROUND_HALF_UP` 格式化，因此 JPY 默认开户余额为 `13`。显式传入 `--opening-balance 12.50` 给 JPY 不会悄悄舍入。
- 基础币种开户后不可更改。展示换算不是兑换交易，不产生新的资金或兑换流水。

### 汇率透明性

默认使用 `config/demo_fx.json` 中的 **DEMO 演示汇率快照**。输出必须显示来源和快照日期；这不是实时市场报价，也不支持真实兑换。自备快照也仅支持明确标为 `DEMO` 的合成汇率，格式见 [FX 快照说明](docs/FX_FORMAT.md)。

```bash
# 查看展示余额，但停用汇率换算。
python3 src/bank.py --data-dir "$DATA_DIR" --no-fx balance

# 使用你明确提供的本地汇率快照，不会联网获取报价。
python3 src/bank.py --data-dir "$DATA_DIR" --fx-file /path/to/snapshot.json balance
```

当展示币种所需汇率不可用时，仍显示可信的基础货币余额，并明确解释无法换算。不要把演示汇率写成“实时汇率”，也不要为缺失货币猜测报价。

## 日报与账本

日报依据开户时保存的账户时区确定当地日期；交易审计时间保存为 UTC。当日变动统计当日充值与工资，**开户余额单独展示，不计入当日收益**。日报不自动充值。

`--date` 的历史日报显示截至所选本地日的记录余额；今天的日报显示已记录的当前余额，不预测当天余下时间。未来日期会被拒绝。展示换算仍使用本次选择的 DEMO 快照，不表示所选日期的真实历史汇率。

账户设置、十进制字符串金额与交易流水持久化在所选数据目录。交易包含唯一 ID、UTC 时间、来源、基础币种、金额和前后余额。写入采用进程间建议锁和临时文件原子替换，以避免并发覆盖；这不是对断电、外部编辑或恶意篡改的全面保证。

未传入 `--data-dir` 时使用项目默认的 `data/ledger.json`。个人使用请优先选择仓库外的私有目录，并自己备份。文件锁只协调遵循同一协议的进程；请勿在 CLI 工作时用编辑器修改账本。

### 重置

```bash
# 仅当你已经确认要重置这个数据目录中的模拟账户时执行。
python3 src/bank.py --data-dir "$DATA_DIR" reset --confirm
```

重置会在同一数据目录保留当前账本的归档，然后移除当前账本。随后可以重新 `init`。这不是清除所有历史数据的隐私擦除功能；归档仍包含账户信息。CLI 不提供自动恢复归档的命令，操作前应保留备份。

### 常见错误

- **未开户 / 已存在账户**：先核对 `--data-dir`。不要通过删除账本或反复 `init` 解决路径错误。
- **账本损坏**：停止写入并保留原文件，核对备份。CLI 不会静默重建损坏账户，`reset` 也不会把损坏文件当成有效账户处理。
- **目录不可写或锁超时**：检查私有目录权限并等待其他进程完成；不要删除正在使用的锁文件。
- **写入结果不确定**：若提示替换已发生但持久化确认失败，先检查 `balance` / `history`；重复充值可能导致额外入账。
- **时区不可用**：使用明确的 `UTC`，或由你在运行环境中准备所需 IANA 时区数据后再开户。
- **容量限制**：单个账本上限 16 MiB。不要手工删改流水来绕过限制；停止写入并保留备份。

## 示例与测试

- [三个可复制场景](examples/README.md)：USD 完整流程、JPY 精度和缺失汇率回退
- [合成日报原始输出](examples/daily-report.txt)：实际 CLI 生成，仅含合成账户
- [配置参考](config/example.json)：说明性示例，CLI **不读取**它作为设置文件
- [本地 DEMO FX 格式](docs/FX_FORMAT.md)：来源、日期、交叉换算与缺失数据处理
- [P1 计划与启用门槛](docs/P1_PLAN.md)
- [变更记录](CHANGELOG.md)

```bash
python3 -m unittest discover -s tests -v
```

测试状态以本次实际测试输出及开发日志为准；README 不替代测试结果。

## 隐私与发布检查

- 不索取银行、支付、投资账户或钱包凭据；不接入这些服务。
- 个人账本、归档、本地配置、环境变量、密钥与令牌均不得提交。`.gitignore` 是辅助防线，不能阻止已被跟踪的文件泄漏。
- 示例只能使用合成账户和合成数据。公开截图也必须清除个人账户名、路径及其他私人信息。
- GitHub Actions 可用于测试与合成演示；不要让公开工作流维护个人账本、打印私人余额或上传私人归档。
- 本轮已按授权创建上述私有仓库并上传 P0 源码，远端源码树核对通过。公开仓库、公开发布与许可证采用仍须经所有者确认。

## 许可状态

**尚未采用开源许可证。** MIT 只是 PRD 的建议方案，需所有者确认。参见 [许可待定说明](LICENSE.pending.md) 与 [MIT 候选方案](docs/LICENSE.MIT.draft.md)。在确认前，不应将此项目描述为“已按 MIT 开源”。

No real funds. No real banking services. **SIMULATED / 虚拟资产**。
