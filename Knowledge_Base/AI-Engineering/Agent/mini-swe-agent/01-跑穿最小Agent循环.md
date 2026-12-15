---
title: 01 · 5 分钟跑穿最小 Agent 循环
date: 2026-12-15
tags: [AI, Agent, mini-swe-agent, 第1课, AgentLoop]
aliases: []
---

# 第 1 课 · 5 分钟跑穿最小 Agent 循环

> **本课不讲配置、不讲 CLI 参数。** 直接绕开 `mini.py` 的工程外壳，用 15 行代码把 `mini-swe-agent` 的核心发动机点着，盯着它吐出来的 **8 条 `messages` Trace**，弄清一个最小 Coding Agent 是如何自己转起来、又如何自己停下来的。

---

## 一、开局悬念：为什么 3 次模型调用只生成了 8 条消息？

如果你直接打开 `src/minisweagent/run/mini.py`，会被 Typer 参数、`-c` 合并、`UNSET` 哨兵和工厂函数挡在门外。但把同目录的 `src/minisweagent/run/hello_world.py`（总共 43 行）剥开，整个 Agent 的组装其实只有下面 5 行：

```python
# src/minisweagent/run/hello_world.py:32-38
agent = DefaultAgent(
    LitellmModel(model_name=model_name),
    LocalEnvironment(),
    **yaml.safe_load(Path(package_dir / "config" / "default.yaml").read_text())["agent"],
)
agent.run(task)
```

为了不花一分钱、不受网络波动干扰，我们把这里的 `LitellmModel` 替换成仓库自带的测试假模型 `DeterministicModel`（同一套 `DefaultAgent + LocalEnvironment` 引擎，零网络即可断点）。

在看代码之前，先运行下面这段脚本，然后盯着它的输出回答一个**反直觉问题**：

> 假模型预设了 **3 轮输出**、本地执行了 **3 条命令**——按理说应该是 `2 条开场 + 3 × (assistant + observation) = 8 条` 正常消息，再加上结束标志应该是 9 条。**为什么最终 `total_messages` 只有 8 条？最后一条 `observation` 去哪了？**

---

## 二、5 分钟实跑：采集一局完整的 Trace

在仓库根目录运行（零成本、无外部 API 调用）：

```bash
cd /Users/comet/WorkSpace/Project/Python/mini-swe-agent
MSWEA_SILENT_STARTUP=1 .venv/bin/python - <<'PY'
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.test_models import DeterministicModel, make_output

model = DeterministicModel(outputs=[
    make_output("先看当前目录", [{"command": "pwd"}], cost=0.01),
    make_output("再看 Python 版本", [{"command": "python3 --version"}], cost=0.02),
    make_output("完成提交", [{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'"}], cost=0.01),
])

agent = DefaultAgent(
    model,
    LocalEnvironment(),
    system_template="You are a minimal coding agent.",
    instance_template="Task: {{task}}",
)
result = agent.run("检查环境")

print("=== RESULT ===")
print(result)
print(f"\n=== STATS ===\nn_calls={agent.n_calls}, cost={agent.cost:.2f}, total_messages={len(agent.messages)}")
print("\n=== MESSAGE TRACE ===")
for i, m in enumerate(agent.messages):
    extra = m.get("extra", {})
    preview = m["content"].replace("\n", " | ")[:80]
    print(f"[{i}] role={m['role']:9s} extra_keys={list(extra.keys())} content={preview!r}")
PY
```

实际运行输出如下：

```text
=== RESULT ===
{'exit_status': 'Submitted', 'submission': 'All done!\n'}

=== STATS ===
n_calls=3, cost=0.04, total_messages=8

=== MESSAGE TRACE ===
[0] role=system    extra_keys=[] content='You are a minimal coding agent.'
[1] role=user      extra_keys=[] content='Task: 检查环境'
[2] role=assistant extra_keys=['actions', 'cost', 'timestamp'] content='先看当前目录'
[3] role=user      extra_keys=['raw_output', 'returncode', 'timestamp', 'exception_info'] content='<returncode>0</returncode> | <output> | /Users/comet/WorkSpace/Project/Python/mi'
[4] role=assistant extra_keys=['actions', 'cost', 'timestamp'] content='再看 Python 版本'
[5] role=user      extra_keys=['raw_output', 'returncode', 'timestamp', 'exception_info'] content='<returncode>0</returncode> | <output> | Python 3.15.2 | </output>'
[6] role=assistant extra_keys=['actions', 'cost', 'timestamp'] content='完成提交'
[7] role=exit      extra_keys=['exit_status', 'submission'] content='All done! | '
```

先用肉眼盯住三个关键现象：
1. **数据全塞在 `extra` 里**：`[2]`、`[4]`、`[6]` 是模型返回的 `assistant` 消息，`actions` 和单步 `cost` 挂在 `m["extra"]` 上；`[3]`、`[5]` 是环境执行后回填的观察结果，`raw_output` 和 `returncode` 也挂在 `extra` 上。
2. **第 3 步没有 `[7] observation`**：`[6]` 执行完 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 后，原本该生成第 3 条 `<returncode>0</returncode>` 消息的位置，直接变成了一条 `role=exit`！
3. **两个核心接口就能换掉模型**：`DefaultAgent` 完全不关心对面是 `LitellmModel` 还是 `DeterministicModel`，因为 `src/minisweagent/__init__.py` 只通过 Python `Protocol`（duck typing）约束了方法签名，没有基类继承。

> **对比真模型只需改 3 行**：如果你把上面的 `model = DeterministicModel(...)` 换成读取 `vlm.yaml` 的 `LitellmModel(**yaml.safe_load(Path("vlm.yaml").read_text())["model"])`，并把 `system_template` / `instance_template` 换成 `default.yaml` 里的模板，下面要拆解的 `DefaultAgent` 主循环**一行都不会变**。

---

## 三、源码解剖：沿着一次 `step()` 追完 30 行核心代码

现在带着上面的 Trace，打开 `src/minisweagent/agents/default.py`，看清 `messages` / `action` / `cost` 到底是怎么穿过引擎的。

### 1. 主循环：靠异常打破 `while True`

```python
# src/minisweagent/agents/default.py:88-124（精简保留主干）
    def run(self, task: str = "", **kwargs) -> dict:
        self.extra_template_vars |= {"task": task, **kwargs}
        self.messages = []
        self.add_messages(
            self.model.format_message(role="system", content=self._render_template(self.config.system_template)),  # -> [0]
            self.model.format_message(role="user", content=self._render_template(self.config.instance_template)),  # -> [1]
        )
        while True:
            try:
                self.step()
                self.n_consecutive_format_errors = 0
            except FormatError as e:
                ...
            except InterruptAgentFlow as e:   # ← 所有正常/受控中断的汇合口！
                self.add_messages(*e.messages)
            except Exception as e:
                self.handle_uncaught_exception(e)
                raise
            finally:
                self.save(self.config.output_path)  # 每一步无论成败都先落盘
            if self.messages[-1].get("role") == "exit":
                break
        return self.messages[-1].get("extra", {})
```

### 2. 单步执行：`step()` 就是把 `query()` 塞进 `execute_actions()`

```python
# src/minisweagent/agents/default.py:126-157
    def step(self) -> list[dict]:
        """Query the LM, execute actions."""
        return self.execute_actions(self.query())

    def query(self) -> dict:
        if 0 < self.config.step_limit <= self.n_calls or 0 < self.config.cost_limit <= self.cost:
            raise LimitsExceeded(
                {"role": "exit", "content": "LimitsExceeded", "extra": {"exit_status": "LimitsExceeded", "submission": ""}}
            )
        if 0 < self.config.wall_time_limit_seconds <= int(time.time() - self._start_time):
            raise TimeExceeded(...)
        self.n_calls += 1
        message = self.model.query(self.messages)           # 1. 问模型拿下一步动作
        self.cost += message.get("extra", {}).get("cost", 0.0)  # 2. 记账
        self.add_messages(message)                          # 3. 追加 assistant 消息（如 [2]）
        return message

    def execute_actions(self, message: dict) -> list[dict]:
        outputs = [self.env.execute(action) for action in message.get("extra", {}).get("actions", [])]
        return self.add_messages(*self.model.format_observation_messages(message, outputs, self.get_template_vars()))
```

### 3. 破案：第 3 条 observation 去哪了？

把视线顺着 `self.env.execute(action)` 移进 `src/minisweagent/environments/local.py:42-56`：

```python
# src/minisweagent/environments/local.py:42-56
        self._check_finished(output)
        return output

    def _check_finished(self, output: dict):
        """Raises Submitted if the output indicates task completion."""
        lines = output.get("output", "").lstrip().splitlines(keepends=True)
        if lines and lines[0].strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" and output["returncode"] == 0:
            submission = "".join(lines[1:])
            raise Submitted(
                {
                    "role": "exit",
                    "content": submission,
                    "extra": {"exit_status": "Submitted", "submission": submission},
                }
            )
```

把这三段代码连成一条数据流，开局的悬念就彻底水落石出了：

```text
第 3 轮 query():
  n_calls 变为 3 → model.query() 返回 [6] → cost 累加到 0.04 → [6] 入队

第 3 轮 execute_actions([6]):
  env.execute({'command': 'echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT...'})
    └─ 命令实际跑完了，stdout 第一行命中标记，returncode == 0
    └─ _check_finished() 直接 raise Submitted(exit消息)
  ⚠️ 异常打断 execute_actions()！
  ⚠️ format_observation_messages() 根本没机会执行，所以不会产生第 3 条 observation！

回到 run():
  except InterruptAgentFlow as e:   # Submitted 是 InterruptAgentFlow 的子类
      self.add_messages(*e.messages) # 把 [7] role='exit' 压入队尾
  finally:
      self.save(...)                 # 保存轨迹
  if self.messages[-1].get("role") == "exit":
      break                          # 退出 while True，返回 [7]['extra']
```

> **架构对照（可参考 `how-agentic` 第 1 章）**：常规教程里的 Agent Loop 往往是在循环条件里写 `if "Finish[" in reply: break`（把终止信号留在模型文本层解析）。而 `mini-swe-agent` 把终止检测下沉到了 **Environment 执行之后**：模型必须真正让环境输出 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 且返回码为 0，由环境抛出 `Submitted` 异常（带上剩余输出作为 `submission`），再由 `Agent.run()` 统一接管收尾。

---

## 四、动手改一点（Break & Verify）

不要只用眼睛看，改两次参数亲自验证边界条件。**先在脑子里预测输出，再跑命令核对。**

### 实验 A：加上 `step_limit=2`，循环会在第几行停？

把第二节脚本里的 `DefaultAgent(...)` 加上一个参数 `step_limit=2`：

```bash
cd /Users/comet/WorkSpace/Project/Python/mini-swe-agent
MSWEA_SILENT_STARTUP=1 .venv/bin/python - <<'PY'
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.test_models import DeterministicModel, make_output

model = DeterministicModel(outputs=[
    make_output("先看当前目录", [{"command": "pwd"}], cost=0.01),
    make_output("再看 Python 版本", [{"command": "python3 --version"}], cost=0.02),
    make_output("完成提交", [{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'"}], cost=0.01),
])

agent = DefaultAgent(
    model,
    LocalEnvironment(),
    system_template="You are a minimal coding agent.",
    instance_template="Task: {{task}}",
    step_limit=2,
)
result = agent.run("检查环境")
print("RESULT:", result)
print("LAST MSG:", agent.messages[-1])
print(f"n_calls={agent.n_calls}, cost={agent.cost:.2f}, total_messages={len(agent.messages)}")
PY
```

**先猜再看实际输出**：
- 轮到第 3 次进 `query()` 时，`self.n_calls` 已经是 2，触发 `0 < self.config.step_limit <= self.n_calls`；
- 异常在 `self.n_calls += 1` **之前**抛出，所以第 3 次模型调用**没有发生**，`cost` 停在 `0.03`；
- 消息队列是 `[0]system, [1]user, [2]assistant, [3]user, [4]assistant, [5]user, [6]exit`，共 **7 条**：

```text
RESULT: {'exit_status': 'LimitsExceeded', 'submission': ''}
LAST MSG: {'role': 'exit', 'content': 'LimitsExceeded', 'extra': {'exit_status': 'LimitsExceeded', 'submission': ''}}
n_calls=2, cost=0.03, total_messages=7
```

### 实验 B：把 `step_limit=2` 换成 `cost_limit=0.025`

把上面的 `step_limit=2` 删掉，改成 `cost_limit=0.025` 跑一次：
- 第 1 步后 `cost = 0.01`（`< 0.025`，放行第 2 步）；
- 第 2 步后 `cost = 0.03`（`>= 0.025`，第 2 步的命令**仍会正常执行完并记录 `[5] user`**）；
- 进第 3 步 `query()` 开头才检查到 `0.025 <= 0.03`，同样在 `n_calls=2, cost=0.03, total_messages=7` 时抛出 `LimitsExceeded` 停机。

> **发现一个设计细节**：`cost_limit` 不是"花超的那一刻立刻中断"，而是**下一轮 `query()` 发起前检查**——也就是说，单步费用允许略微超出 `cost_limit`（比如 `0.025` 实际停在 `0.03`）。这正是 [AgentConfig](file:///Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/agents/default.py#L29) 注释里写 `Stop agent after exceeding (!) this cost.` 的原因。

---

## 五、设计与迁移追问（用自己的话过关）

不做概念背诵题，试着用自己的话想清楚这 3 个问题（想不透的地方就是后面课程要挖的坑）：

1. **Trace 里 `[3]` 和 `[5]` 的 `role` 都是 `"user"`，为什么不是 `"tool"`？**
   > 线索：本课用的 `DeterministicModel` 走的是纯文本模式（`actions_text.py`）。如果你自建模型（`vlm.yaml`）默认用的 `LitellmModel` 走的是原生 `tool_calls`，那里的 observation `role` 还是 `"user"` 吗？第 3 课揭晓。
2. **如果第 3 步的命令写成 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && false`（退出码是 `1`），循环会结束吗？**
   > 对照 `local.py:48` 的条件自己判断，再改一行脚本验证一下。
3. **为什么 `DefaultAgent.run()` 要把 `self.save(self.config.output_path)` 放在 `finally:` 里，而不是 `while True` 结束之后？**
   > 思考：如果某一次 `env.execute()` 跑一半发生未捕获异常，或用户 `Ctrl+C` 中断，`finally` 保住了什么？

---

## 六、本课源码定位速查

| 作用 | 位置 |
| :--- | :--- |
| 最简 Python 调用入口（43 行） | `src/minisweagent/run/hello_world.py` |
| 三大 Protocol 签名定义 | `src/minisweagent/__init__.py:43-80` |
| Agent 主循环、`step()` / `query()` / `execute_actions()` | `src/minisweagent/agents/default.py:88-157` |
| 异常控制流家族 | `src/minisweagent/exceptions.py:1-26` |
| 命令执行与 `Submitted` 提交检测 | `src/minisweagent/environments/local.py:24-56` |
| 零成本假模型 `DeterministicModel` | `src/minisweagent/models/test_models.py:16-143` |

> **下节预告（第 2 课 · 异常即控制流）**：为什么 `FormatError` 在 `DefaultAgent.run()` 里被单独拎出一个 `except` 分支，还要多写一行 `self.cost += e.messages[0].get("extra", {}).get("cost", 0.0)`？不补这行账单会出什么 bug？
