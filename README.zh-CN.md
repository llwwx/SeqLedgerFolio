<div align="center">

<img src="assets/banner.zh-CN.svg" alt="SeqLedgerFolio · 事件流应该从哪里恢复？" width="100%">

[English](README.md) · **简体中文** · [持续集成](https://github.com/llwwx/SeqLedgerFolio/actions/workflows/ci.yml)

</div>

**检查事件流中的缺口、内容冲突和乱序到达，找出各条流需要开始重放的序号。**

[快速开始](#快速开始) · [集成示例](#集成示例) · [输入与输出](#输入与输出) · [命令行参考](#命令行参考) · [开发验证](#开发验证)

## 一分钟试跑

流 `s` 的序号 1 出现两种载荷。流 `t` 已收到 0 和 2，却缺少 1。两条流都应从 1 开始核对，原因各不相同。

在仓库根目录用 Python 3.11 或更高版本运行

```bash
python seqledgerfolio.py examples/resume.json --json
```

[输入](examples/resume.json) → [完整报告](examples/resume.report.json)，`REVIEW`，退出码 `1`。

<details>
<summary>查看 JSON 示例</summary>

报告中的 `summary`

```json
{
  "unique_events": 4,
  "retransmissions": 0,
  "conflicts": 1,
  "missing_events": 2,
  "reordered": 0,
  "out_of_range": 0,
  "contiguous_events": 1
}
```

</details>

<img src="assets/concept.zh-CN.svg" alt="s 在序号 1 出现内容冲突，t 则缺少序号 1。两条流都从 1 恢复，原因各不相同。" width="100%">

> 确认检查点前，先解决 s 中的内容冲突。t 可保留序号 0，再补取缺少的序号 1。

## 如何使用恢复位置

设置 `checkpoints: true` 后查看 `details.checkpoints`。从各流声明的起始序号出发，`contiguous_through` 表示载荷一致且连续的最后一个序号。起始项就有问题时该值为 `null`。整条流完整时，`resume_at` 和 `reason` 均为 `null`。按最早的问题序号决定恢复位置，与到达顺序无关。

`contiguous_events` 汇总各流连续前缀的长度。同内容重传不重复计数。越界事件和独立的乱序策略仍可能触发复核。工具不会确认或重放事件。

## 为什么用 SeqLedgerFolio

- 重传掩盖内容冲突。
- 序号缺失。
- 迟到事件看似丢失。

## 工作原理

按流和序号建立索引。同一序号的载荷经 JSON 规范化后完全相同才算重传，否则视为冲突。缺失序号以闭区间表示，不展开巨大缺口。按到达顺序出现的序号回退单独计数。

## 快速开始

在仓库根目录使用 **Python 3.11 或更高版本** 即可运行，只需标准库。

```bash
python seqledgerfolio.py examples/clean.json
python -m pip install .
seqledgerfolio examples/clean.json --json
```

下一条命令预期返回退出码 1。查看报告即可定位触发复核的原因。

```bash
seqledgerfolio examples/flagged.json
```

<img src="assets/demo.zh-CN.svg" alt="SeqLedgerFolio 终端实录，clean.json 退出码 0，flagged.json 退出码 1" width="100%">

## 集成示例

### 只改一处，验证判定边界

在内存中修改通过检查的样例，观察判定如何改变。原文件保持不变。

```python
import json
from pathlib import Path
from seqledgerfolio import analyze

path = Path("examples/clean.json")
payload = json.loads(path.read_text(encoding="utf-8"))
assert analyze(payload, path.parent)["ok"]
payload["events"][1]["payload"]["x"] = 2
report = analyze(payload, path.parent)
assert not report["ok"]
print(report["summary"])
```

预期摘要

```json
{
  "unique_events": 3,
  "retransmissions": 0,
  "conflicts": 1,
  "missing_events": 0,
  "reordered": 1,
  "out_of_range": 0
}
```

### 持续集成检查

安装后可在流水线中运行通过样例并保存 JSON 报告。将输入路径换成自己的文件即可执行相同检查。

```bash
seqledgerfolio examples/clean.json --json > report.json
```

## 输入与输出

`ranges` 将每条流映射到包含两端的非负整数范围 `[first, last]`。`events` 的每条记录包含 `stream`、`seq` 和 JSON 载荷 `payload`。可选布尔值 `reject_reordering` 控制是否因乱序触发复核。

下表列出 [clean.json](examples/clean.json) 和 [flagged.json](examples/flagged.json) 的字段。括号内为集合大小，横线表示该样例未提供此字段。

| 输入字段 | clean | flagged |
| --- | --- | --- |
| `ranges` | 对象 (1) | 对象 (1) |
| `events` | 数组 (4) | 数组 (3) |

报告包含版本 `schema_version`、布尔判定 `ok`、摘要 `summary` 和明细 `details`。以下为两份样例的实测摘要。

| 摘要字段 | clean | flagged |
| --- | --- | --- |
| `unique_events` | `3` | `2` |
| `retransmissions` | `1` | `0` |
| `conflicts` | `0` | `1` |
| `missing_events` | `0` | `1` |
| `reordered` | `1` | `0` |
| `out_of_range` | `0` | `0` |

[clean.report.json](examples/clean.report.json) · [flagged.report.json](examples/flagged.report.json)

## 命令行参考

```text
seqledgerfolio [-h] [--version] [--json] input
```

使用 `--json` 输出结构化报告，`--version` 查看版本，`-h` 显示帮助。

| 退出码 | 含义 |
| ---: | --- |
| 0 | 输入通过了所配置的检查。 |
| 1 | 输入有效，检查结果需要复核。请查看 `details`。 |
| 2 | 命令或输入有误。请查看标准错误流后再试。 |

## 适用范围与限制

序号起点和完整的预期范围由调用方声明。载荷中的元数据也参与重传判定。检查不能证明整个分布式系统的一致性。

## 开发验证

<img src="assets/badges.zh-CN.svg" alt="Python 3.11+，仅用标准库，版本 0.1.0，0BSD" width="490">

仓库的[工作流](.github/workflows/ci.yml)覆盖 Linux、Windows、macOS 和 Python 3.11、3.12。可在干净的环境中从仓库根目录用 Bash 复核。

```bash
python -m pip install build "ruff==0.17.8"
ruff check .
ruff format --check .
python -m build
python -m pip install dist/*.whl
python -m unittest discover -s tests -v
python tools/check_release.py
```

[测试](tests/) · [贡献指南](CONTRIBUTING.md) · [更新记录](CHANGELOG.md)

## 许可证

[Zero-Clause BSD (0BSD)](LICENSE)
