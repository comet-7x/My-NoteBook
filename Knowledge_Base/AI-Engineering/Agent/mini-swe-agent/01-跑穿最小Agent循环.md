---
title: 01 · 最小 Agent 循环
date: 2026-12-16
tags: [AI, Agent, mini-swe-agent, 第1课, control_flow]
aliases: []
---

# 第 1 课：最小 Agent 循环

> 参考资料：[`minimal-agent.com`](https://minimal-agent.com/#our-first-prototype-in-50-lines) · [`docs/advanced/control_flow.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/control_flow.md)

## 1. Agent 在做什么

大模型本身只能输入文字、输出文字，不能直接操作你的电脑终端。

Coding Agent 做的事，就是在模型外面套一个 `while` 循环，替它执行命令并把结果传回去：

1. 把目前的对话记录发给模型；
2. 模型回复接下来想执行的终端命令（例如 `pwd`）；
3. 程序在本地运行这条命令，拿到输出；
4. 把输出放回对话记录，再发给模型；
5. 重复上面的过程，直到模型输出约定好的结束信号。

在 `mini-swe-agent` 中，这几步拆成三个类：

- **`Model`**：负责请求模型，并解析出要执行的命令；
- **`Environment`**：负责在本地（或容器里）执行 bash 命令；
- **`Agent`**：保存对话记录，用循环把 `Model` 和 `Environment` 串起来。

---

## 2. 对话记录 `messages` 的结构

对话记录是一个 Python 列表 `messages: list[dict]`，里面每一条消息都是一个字典：

```python
{
    "role": "assistant",          # 这条消息是谁发的
    "content": "先看当前目录",     # 消息正文
    "extra": { ... }              # 给程序用的附加数据
}
```

- **`role`**：表示消息来源。常见的有：
  - `"system"`：开头给模型的规则说明；
  - `"user"`：用户输入的任务（在纯文本模式下，也用来把终端输出转述给模型）；
  - `"assistant"`：模型的回复；
  - `"exit"`：`mini-swe-agent` 用来标记运行结束的内部消息。
- **`content`**：文本内容。
- **`extra`**：框架记录的内部字段（如解析出的命令 `actions`、单步花费 `cost`、命令退出码 `returncode`、结束状态 `exit_status`）。请求大模型前会去掉 `extra`，模型只看 `role` 和 `content`。

---

## 3. 运行一个 2 步的最小例子

为了不依赖网络和 API Key，这里用仓库自带的测试模型 [`DeterministicModel`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/models/test_models.py#L104-L130)。它可以提前指定模型每一轮返回什么：

- 第 1 轮返回：`"先看当前目录"`，命令为 `pwd`；
- 第 2 轮返回：`"交卷完成"`，命令为 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 和 `echo 'All done!'`。

在仓库根目录运行：

```bash
cd /Users/comet/WorkSpace/Project/Python/mini-swe-agent
MSWEA_SILENT_STARTUP=1 .venv/bin/python - <<'PY'
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.test_models import DeterministicModel, make_output

model = DeterministicModel(outputs=[
    make_output("先看当前目录", [{"command": "pwd"}], cost=0.01),
    make_output("交卷完成", [{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'"}], cost=0.01),
])

agent = DefaultAgent(
    model,
    LocalEnvironment(),
    system_template="You are a helpful coding assistant.",
    instance_template="Task: {{task}}",
)

result = agent.run("看看当前在哪个文件夹")
print("最终结果:", result)
for i, m in enumerate(agent.messages):
    print(f"[{i}] role={m['role']:9s} | content={m['content']!r} | extra={m.get('extra', {})}")
PY
```

输出共 6 条消息（`[0]` 到 `[5]`）：

```text
最终结果: {'exit_status': 'Submitted', 'submission': 'All done!\n'}
[0] role=system    | content='You are a helpful coding assistant.' | extra={}
[1] role=user      | content='Task: 看看当前在哪个文件夹' | extra={}
[2] role=assistant | content='先看当前目录' | extra={'actions': [{'command': 'pwd'}], 'cost': 0.01, 'timestamp': ...}
[3] role=user      | content='<returncode>0</returncode>\n<output>\n/Users/comet/WorkSpace/Project/Python/mini-swe-agent\n</output>' | extra={'raw_output': '/Users/comet/WorkSpace/Project/Python/mini-swe-agent\n', 'returncode': 0, 'timestamp': ..., 'exception_info': ''}
[4] role=assistant | content='交卷完成' | extra={'actions': [{'command': "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'"}], 'cost': 0.01, 'timestamp': ...}
[5] role=exit      | content='All done!\n' | extra={'exit_status': 'Submitted', 'submission': 'All done!\n'}
```

---

## 4. 一步步看这 6 条消息怎么生成的

对照 [`src/minisweagent/agents/default.py`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/agents/default.py#L88-L157)，整个过程按顺序发生：

### 初始化
调用 `agent.run("看看当前在哪个文件夹")` 后，`DefaultAgent` 先往 `self.messages` 写入两条消息：
- **`[0]`**：用 `system_template` 生成的系统消息；
- **`[1]`**：用 `instance_template` 填入任务 `{{task}}` 后的用户消息。

### 第 1 轮循环（`step()`）
1. **调用模型（`self.query()`）**：把 `[0, 1]` 传给 `model.query()`，拿到 `[2] role="assistant"`，追加进 `self.messages`，并把 `extra['cost']` 累加到 `self.cost`。
2. **执行命令（`self.execute_actions()`）**：取出 `[2]` 的 `extra['actions']`，调用 `LocalEnvironment.execute()` 在本机运行 `pwd`。命令返回路径和退出码 `returncode = 0`（终端约定 `0` 表示成功，非 `0` 表示失败）。
3. **写回结果**：`model.format_observation_messages()` 把输出和退出码拼成 `<returncode>0</returncode>...`，作为 **`[3] role="user"`** 追加进 `self.messages`。
   > 这里用的是纯文本测试模型，没有独立工具消息类型，所以终端结果用 `role="user"` 传回模型。真实模型默认使用原生 `tool_calls`，返回结果的角色会是 `"tool"`，第 2 课会展开讲。
4. **判断结束**：`run()` 检查最后一条消息的 `role` 是否为 `"exit"`。此时 `[3]` 是 `"user"`，继续下一轮。

### 第 2 轮循环（`step()`）
1. **再次调用模型（`self.query()`）**：模型这次看到 `[0, 1, 2, 3]`，返回 **`[4] role="assistant"`**，准备执行 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'`。`[4]` 先被加入 `self.messages`。
2. **检测结束条件（`self.execute_actions()`）**：`LocalEnvironment.execute()` 运行命令后，调用 [`LocalEnvironment._check_finished()`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/environments/local.py#L45-L56)。它检查两个条件：
   - 输出第一行去掉首尾空白后是否为 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`；
   - `returncode` 是否等于 `0`。
   两个条件都满足，于是把后面的内容 `'All done!\n'` 记为 `submission`，并直接抛出异常 `raise Submitted(...)`，异常里携带一条 `role="exit"` 的消息。
3. **异常中断与退出**：因为异常打断了 `execute_actions()`，这一步不会再生成 `role="user"` 的观察消息。外层 `run()` 里的 `except InterruptAgentFlow as e:` 接住异常，把异常带着的消息放进 `self.messages`——即 **`[5] role="exit"`**。随后循环条件满足，退出 `while True`，`agent.run()` 返回 `[5]` 的 `extra` 字典。

---

## 5. 对应到 `DefaultAgent` 控制流

官方 [`docs/advanced/control_flow.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/control_flow.md) 里的核心结构，去掉次要分支后就是这几行：

```python
while True:
    try:
        message = self.query()          # 1. 问模型，写入 assistant 消息
        self.execute_actions(message)   # 2. 执行命令，写入结果（满足提交条件时抛 Submitted）
    except InterruptAgentFlow as e:     # 统一接住 Submitted / LimitsExceeded 等流程异常
        self.add_messages(*e.messages)
    if self.messages[-1].get("role") == "exit":
        break
```

用继承自 [`InterruptAgentFlow`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/exceptions.py#L1-L26) 的异常来控制停机，比层层传递状态标志位更直接：`LocalEnvironment` 或 `query()` 发现需要中断时直接把消息放进异常抛出，最外层的 `while True` 统一把消息加入 `self.messages` 并判断是否退出。

---

## 6. 改一行试试：命令失败时会怎样

如果命令虽然打印了 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`，但退出码是非 0，`_check_finished()` 不会触发 `Submitted`。下面把第 2 步改成 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && false`（退出码为 `1`），并加上第 3 步重新提交：

```bash
cd /Users/comet/WorkSpace/Project/Python/mini-swe-agent
MSWEA_SILENT_STARTUP=1 .venv/bin/python - <<'PY'
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.test_models import DeterministicModel, make_output

model = DeterministicModel(outputs=[
    make_output("先看当前目录", [{"command": "pwd"}]),
    make_output("尝试交卷但命令失败", [{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && false"}]),
    make_output("重新交卷", [{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'Recovered!'"}]),
])

agent = DefaultAgent(
    model,
    LocalEnvironment(),
    system_template="You are a helpful coding assistant.",
    instance_template="Task: {{task}}",
)
print("最终结果:", agent.run("看看当前在哪个文件夹"))
for i, m in enumerate(agent.messages):
    print(f"[{i}] role={m['role']:9s} | content={m['content']!r}")
PY
```

输出会多出一组 `[5]` 和 `[6]`：第 2 步失败后返回 `<returncode>1</returncode>`，循环继续跑到第 3 步才结束：

```text
[4] role=assistant | content='尝试交卷但命令失败'
[5] role=user      | content='<returncode>1</returncode>\n<output>\nCOMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\n</output>'
[6] role=assistant | content='重新交卷'
[7] role=exit      | content='Recovered!\n'
```

---

## 7. 小练习

1. 如果 `messages` 最后一条是 `role="user"`，循环下一轮会做什么？最后一条变成什么 `role` 时循环才会 `break`？
2. `extra` 里保存了 `actions`、`cost`、`returncode` 等字段，这些字段会原样发给大模型吗？
