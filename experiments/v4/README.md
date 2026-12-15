# Article-EX V4 实验执行

本目录对应 2026-12-13 的[研究方案 V4 与实验协议 V1](../../出版汇报/07_后续研究设计/V4实验协议/README.md)。历史课堂汇报使用另一条版本线 `ppt_analysis_v5`。[历史汇报](../../出版汇报/06_学术统计与制图_v5/README.md)

[当前 GPT 路线与预算](gpt_sol_route_update_2026-12-15.md) · [此前 Claude 路线更新](claude_route_update_2026-12-15.md) · [Study 2 材料](materials/README.md) · [12月13日实施快照](implementation_report_2026-12-13.md)

## 安装和离线运行

从仓库根目录运行，建议采用隔离的 Python 3.11+ 环境。旧项目的 `.venv-desktop` 也可直接复用。项目本次实测为 Python 3.14.3。

```powershell
python -m pip install -r experiments/v4/requirements.txt
python -m unittest discover -s experiments/v4/tests -v
python -m experiments.v4 audit
python -m experiments.v4 mock --study study1 --phase pilot
python -m experiments.v4 mock --study study1 --phase formal
python -m experiments.v4 mock --study study2 --phase pilot
python -m experiments.v4 mock --study study2 --phase formal
```

`audit` 用原始分支框、固定种子和协议指定的随机算法复算顺序，逐行与原矩阵比对。四种 Study／阶段均可离线执行，Study 2 仅在 mock 模式中随命令生成明显标记的本地测试材料。全部模拟产物封闭在 `local_runs/mock/`，其中每个 manifest 指纹有独立目录。

## Study 1 技术预实验

1. 将 [凭证模板](config/credentials.template.txt) 复制到本地未追踪的 `.env.v4`，或使用旧项目环境文件的本地路径。GPT 和 Claude 共用 `RELAY_API_KEY`。可使用系统环境变量，也可由 `--env-file` 读取本地。系统环境变量优先。
2. 执行下方只读探测及预算估算。默认 GPT（`gpt-5.6-sol`）和 Claude 经原中转，DeepSeek 和 Qwen 使用官方方案。Claude 固定使用 Anthropic Messages 协议。配置 `V4_GPT_CHANNEL=official` 可选 OpenAI 官方的同一个模型 ID，需该账户目录核实及研究者确认。完整四模型目录通过后，`prepare` 方可写入计划文件。
3. 准备命令会写入本地 manifest、探测记录和默认未批准的授权模板。研究者明确批准具体方案和预算后，授权记录需绑定同一 manifest 指纹、16 个任务和各币种预算。进入真实调用后顺序发送。授权文件存本地运行目录。
4. 技术验收按原协议检查所有状态可追溯、每个模型有中文及英文成功可解析结果、整体至少 14/16 可解析。接口和文献核验耗时另实测。正式 120 个任务在技术门槛通过、协议确认及独立授权后才能准备并执行。

```powershell
python -m experiments.v4 probe --env-file .env.v4 --include-alternate-routes
python -m experiments.v4 estimate --env-file .env.v4
python -m experiments.v4 prepare --study study1 --phase pilot --env-file .env.v4
# 以下命令仅用于研究者已经批准，并配置好对应本地授权文件的阶段
python -m experiments.v4 run --study study1 --phase pilot --env-file .env.v4 --authorization experiments/v4/local_runs/live/article_ex_v4_protocol_v1_r2_gpt_sol/study1/pilot/authorization.json
python -m experiments.v4 status --study study1 --phase pilot
```

`probe` 和 `prepare` 只发账户目录 GET。`run` 先核对授权、配置和目录，再请求生成。官方目录或中转目录的精确 ID 命中是可用性预检，提示词和参数能否正常完成生成由获授权的技术预实验验证。授权预算是可审计估算边界，服务商可能按实际账单另行结算。

## 数据及断点恢复

`local_runs/live/<protocol_id>/<study>/<phase>` 按协议、研究和阶段分隔。首轮技术预实验保持原路径 `local_runs/live/study1/pilot`；`manifest.json` 固定协议指纹、实际发送体、参数、路线、任务和费用估算。程序顺序记录 `attempts/`、`raw/`、`events/` 和 `normalized/`。原始响应存 HTTP 响应正文，若上游回显已知请求凭证，仅相同凭证字面值做脱敏；保留其余内容及返回模型标识、请求标识、用量和延时。状态、原始正文与解析结果分开。

- 发送前先独占写入 attempt；存在即消耗该任务的唯一发送机会。超时和中断后从同一运行目录继续，保留送达未知。已收到原文但尚未解析时，重启只从原文完成解析。
- 若意外退出遗留 `run.lock`，先确认该 PID 不再运行，再移走失效锁。保留原 manifest、attempt 和所有记录；重复使用原命令恢复尚未尝试的任务。同步目录如发生冲突，先检查真实状态。
- Study 1 保留原始排序与全部对象。缺字段、超额项、重复候选和无法解析均显式保留。null 占位不当作推荐；无法解析与有效零条分开。作品身份或期刊归属需依据独立来源核验。
- Study 2 用审批过的论文书目证据和匿名卡片进入输入冻结，TSV 按固定配置分配模拟标签。每次通过卡片指纹与候选位置还原真实内容 ID 和标签。只有整数 1 或 2 的明确选择算有效。

真实环境文件、私有工作空间地址、授权文件、模型请求与结果保留本地。可公开的候选元数据和脱敏验证记录在本目录版本化。旧项目核验流程入口为 `python -m src.verify`（具体功能与参数见历史项目）；V4 后续按发表年份与期刊制度归属规则重新判定。
