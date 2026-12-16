---
title: 01 · 从官网 50 行原型到真实 DefaultAgent（含 v1→v2 桥接）
date: 2026-12-16
tags: [AI, Agent, mini-swe-agent, 第1课, control_flow]
aliases: []
---

# 第 1 课 · 从官网 50 行原型到真实 `DefaultAgent`

> **本课教材**：[`minimal-agent.com`](https://minimal-agent.com/)（你已读完） → [`docs/advanced/control_flow.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/control_flow.md) + [`docs/advanced/v2_migration.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/v2_migration.md)
> **本课目标**：把你在官网刚建立的「50 行循环 + 异常控制流 + 三模块拆分」心智模型，**一一对应到仓库 v2.4.6 真实源码**，彻底搞懂那条 8 消息 Trace 里每一行是怎么长出来的。

---

## 一、从官网（v1 心智模型）到当前仓库（v2.4.6）的 4 个变化

官网 [`minimal-agent.com`](https://minimal-agent.com/) 展示的是贴近 v1 设计的教学版，而你本地读到的仓库是 **v2.4.6**。对照 [`docs/advanced/v2_migration.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/v2_migration.md)，核心只变了这 4 件事（不用重新学，做个映射就行）：

| 你在官网 `minimal-agent.com` 看到的 | 仓库 v2.4.6 真实实现（`docs/advanced/v2_migration.md`） |
| :--- | :--- |
| 异常分为 `NonterminatingException` 和 `TerminatingException` 两棵树 | 统一收拢为单一基类 [`InterruptAgentFlow`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/exceptions.py#L1-L26)；靠消息里的 `role == "exit"` 决定循环是否终止 |
| `Agent` 自己从 LM 文本里用正则 `parse_action()`、自己格式化 observation | 解析动作和格式化 observation 下沉给 **`Model`**；`DefaultAgent` 只管调 `model.query()` 和 `model.format_observation_messages()` |
| 消息只有 `{"role": ..., "content": ...}`，默认用代码块正则解析动作 | 默认改用原生 **`tool_calls`**（text-based 退居可选项）；元数据（`actions`、`cost`、`returncode`、`exit_status`）全部装进消息的 **`extra` 字段** |
| `agent.run(task)` 返回 `(submission, exit_status)` 元组 | 返回最后一条退出消息的 `extra` 字典（例如 `{"exit_status": "Submitted", "submission": "..."}`） |

---

## 二、官方控制流图对照真实 `DefaultAgent`

[`docs/advanced/control_flow.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/control_flow.md#L14-L46) 给出了整个引擎唯一的骨架，顺着它读 [`src/minisweagent/agents/default.py`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/agents/default.py#L88-L157) 只需要看 4 个方法：

```text
DefaultAgent.run(task)
  ├── 初始化 messages = [system, user(task)]
  └── while True:
        try:
          step()
            ├── query()            # 1. 查 step_limit / cost_limit / wall_time_limit
            │                      # 2. n_calls += 1 → model.query(messages) → cost += extra.cost → add_messages(message)
            └── execute_actions()  # 3. 逐个 env.execute(action)（若提交则在此抛 Submitted）
                                   # 4. model.format_observation_messages(...) → add_messages(...)
        except FormatError as e:   # 单步解析失败：补记这次失败调用的 cost，连续超限则塞入 role="exit"
        except InterruptAgentFlow as e:
          add_messages(*e.messages) # Submitted / LimitsExceeded / TimeExceeded / UserInterruption 都走这里
        finally:
          save(output_path)        # 每轮结束（包括异常）都落盘一次轨迹
        if messages[-1].get("role") == "exit":
          break
```

> **重点对照 `control_flow.md` 的核心观点**：为什么不用 `state == "FINISHED"` 这类标志位，而要用 `InterruptAgentFlow` 异常？因为无论是第几层调用（`query()` 里超限、`LocalEnvironment.execute()` 里检测到提交、还是交互模式用户按 `Ctrl+C`），**直接 `raise` 一条或多条消息，外层 `run()` 统一接住并 `add_messages(*e.messages)`**，看见 `role == "exit"` 就 `break`。

---

## 三、对照你跑出的 8 条 Trace，逐条破案

你用 [`DeterministicModel`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/models/test_models.py) + `DefaultAgent` + `LocalEnvironment` 跑出过这份真实输出：

```text
=== RESULT ===
{'exit_status': 'Submitted', 'submission': 'All done!\n'}
n_calls=3, cost=0.04, total_messages=8

[0] role=system    extra_keys=[]                                                content='You are a minimal coding agent.'
[1] role=user      extra_keys=[]                                                content='Task: 检查环境'
[2] role=assistant extra_keys=['actions', 'cost', 'timestamp']                  content='先看当前目录'
[3] role=user      extra_keys=['raw_output', 'returncode', 'timestamp', 'exception_info'] content='<returncode>0</returncode>...'
[4] role=assistant extra_keys=['actions', 'cost', 'timestamp']                  content='再看 Python 版本'
[5] role=user      extra_keys=['raw_output', 'returncode', 'timestamp', 'exception_info'] content='<returncode>0</returncode>...'
[6] role=assistant extra_keys=['actions', 'cost', 'timestamp']                  content='完成提交'
[7] role=exit      extra_keys=['exit_status', 'submission']                     content='All done!\n'
```

对着 `control_flow.md` 和 `v2_migration.md`，之前让你卡住的 4 个疑问可以一次解开：

1. **为什么模型是第 `[6]` 条发完命令，还要多出第 `[7]` 条 `role=exit`，而不是直接在 `[6]` 停？**
   - 第 `[6]` 条 `assistant` 消息只是模型**请求执行** `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'`；
   - `DefaultAgent.query()` 先把 `[6]` 放进 `messages` 并返回，接着 `execute_actions([6])` 把命令交给 [`LocalEnvironment.execute()`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/environments/local.py#L24-L43)；
   - 命令执行完后，[`_check_finished()`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/environments/local.py#L45-L56) 检测到同时满足三件事：① 首行去掉空白后等于 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`、② `returncode == 0`——立刻 `raise Submitted({"role": "exit", "content": submission, "extra": {"exit_status": "Submitted", "submission": submission}})`；
   - 异常打断了后续的 `format_observation_messages(...)`，所以本来该长成第 3 条 observation 的位置，直接变成了 `[7] role=exit`，随后触发 `if self.messages[-1].get("role") == "exit": break`。

2. **为什么 `[3]` 和 `[5]`（命令执行结果）的 `role` 是 `"user"`，而不是 `"tool"`？**
   - 见 [`docs/usage/output_files.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/usage/output_files.md#L53-L84) 的说明：
     - 用**纯文本模式**（`DeterministicModel` / `litellm_textbased`）时，模型本身没有调用 `tool_calls` API，所以命令结果必须伪装成 `role="user"` 喂回给模型；
     - 用 v2 默认的**原生工具调用模式**（`LitellmModel`）时，`assistant` 消息会带 `tool_calls`，而 observation 消息的 `role` 才是 `"tool"`（且带 `tool_call_id`）——这正是第 2 课的主角。

3. **`extra` 里的字段分别干什么用？模型看得到吗？**
   - 如 [`docs/advanced/v2_migration.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/v2_migration.md#L119-L130) 所述，v2 直接保留模型原生消息结构，把所有框架内部元数据塞进 `extra`：
     - `assistant` 消息的 `extra`：`actions`（解析出来的命令列表给 `Environment` 用）、`cost`（单次计费给 `Agent` 累加）、`timestamp`；
     - `observation` 消息的 `extra`：`returncode`（整数退出码，`0` 为成功，异常时为 `-1`）、`raw_output`（未套模板前的原始 stdout）、`exception_info`、`timestamp`；
     - `exit` 消息的 `extra`：`exit_status`、`submission`，最终作为 `agent.run()` 的返回值。
   - **模型下一轮请求时，只能看到 `content`（以及原生 `tool_calls`）**，`extra` 会在发给 API 前被剥离（第 2 课看 `litellm_model.py` 源码验证）。

4. **为什么官方文档说“无状态 `subprocess` 执行”（[`docs/faq.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/faq.md#L102-L120)）？**
   - 每条 `action` 都是独立的子进程调用，不会维护一个常驻交互式 shell（避免判断命令何时结束、被交互程序卡死、或某条坏命令把整个 shell 弄崩）。代价是 `cd` 和 `export` 不会跨步保留，模型需要在同一条命令里自己写 `cd ... && ...`。

---

## 四、最小验证记录（Break & Verify）

下面两个对照实验把 `DefaultAgent.query()` 里的熔断边界直接跑了出来（在仓库根目录用 `.venv/bin/python` 验证）：

- **实验 A（`step_limit=2`）**：第 2 步正常跑完（`[5]` 写入），第 3 次进入 [`query()`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/agents/default.py#L130-L152) 开头命中 `0 < self.config.step_limit <= self.n_calls`，在 `n_calls += 1` 之前抛出 `LimitsExceeded` → 最终 `n_calls=2, cost=0.03, total_messages=7`，`[6]` 直接是 `role=exit`。
- **实验 B（`cost_limit=0.025`）**：第 2 步花费 `0.02` 后总花费已达 `0.03`（已超过 `0.025`），但**第 2 步的命令仍会执行完并记录 `[5]`**，直到第 3 步 `query()` 开头检查 `0 < self.config.cost_limit <= self.cost` 才抛 `LimitsExceeded`。
  > 这说明 `cost_limit` 是**跨步前检查**（"after exceeding"），允许最后一步略微超预算。

---

## 五、本课过关自测（用自己的话回答，准备进第 2 课）

试着用 1–2 句话自测下面 3 个问题：

1. 在官网原型里你见过 `TerminatingException` 和 `NonterminatingException`，在当前仓库 `default.py` 里，它们合并成了什么？`run()` 靠什么判断「这条异常加完消息后是要 `break`，还是继续下一轮 `while True`」？
2. 如果第 3 步的模型把命令写成了 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && false`，`LocalEnvironment` 会触发 `Submitted` 吗？（对照 [`local.py#L48`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/environments/local.py#L48)）
3. `DefaultAgent.run()` 把 `self.save(self.config.output_path)` 放在 `finally:` 里而不是 `while True` 结束之后，解决了什么工程问题？

> **第 2 课预告**：切进 [`docs/models/local_models.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/models/local_models.md) + `litellm_model.py` + `actions_toolcall.py`，揭开你踩过的两个坑：① 为什么自建 `vlm.yaml` 要写 `cost_tracking: ignore_errors`？② `returncode: -1` / `action was not executed` 是在哪一行代码里塞进 `messages` 的？
