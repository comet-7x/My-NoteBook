---
title: 01 · 最小 Agent 循环
date: 2026-12-16
tags: [AI, Agent, mini-swe-agent, 第1课, control_flow]
aliases: []
---

# 第 1 课：最小 Agent 循环

> 参考资料：[`minimal-agent.com`](https://minimal-agent.com/#our-first-prototype-in-50-lines) · `docs/advanced/control_flow.md`

## 1. Agent 在做什么

大模型本身只能输入文字、输出文字，不能直接操作你的电脑终端。

Coding Agent 做的事，就是在模型外面套一个 `while` 循环（不断重复执行同一套步骤，直到满足退出条件），替它运行命令并把结果传回去：

1. 把目前的对话记录发给模型；
2. 模型回复接下来想执行的终端命令（例如 `pwd`，意思是“打印当前工作目录路径”）；
3. 程序在本地的 bash（最常见的命令行解释器，用来接收并执行终端命令）里运行这条命令，拿到输出；
4. 把输出放回对话记录，再发给模型；
5. 重复上面的过程，直到模型输出约定好的结束信号。

在 `mini-swe-agent` 中，这几步拆成三个类：

- **`Model`**：负责请求模型，并从回复里解析出要执行的命令；
- **`Environment`**：负责在本地（或容器里）执行命令；
- **`Agent`**：保存对话记录，用循环把 `Model` 和 `Environment` 串起来。

---

## 2. 对话记录 `messages` 的结构

对话记录是一个 Python 列表（`list`，按顺序存放多项数据），叫 `messages`。列表里的每一条消息都是一个字典（`dict`，由“键: 值”组成的结构）：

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
- **`content`**：消息的文本内容。
- **`extra`**：框架自己记录的内部字段，常见包括：
  - `actions`：从模型回复中解析出的待执行命令列表；
  - `cost`：这一次模型调用的花费（美元）；
  - `returncode`：命令退出码（终端约定：`0` 表示执行成功，非 `0` 表示失败）；
  - `exit_status`：任务结束的原因（例如 `"Submitted"` 表示模型主动提交完成）。

发请求给大模型前，框架会去掉 `extra`，模型只能看到 `role` 和 `content`。

---

## 3. 运行一个 2 步的最小例子

平时连真实大模型需要网络和 API Key（调用云端模型服务的付费密钥）。为了先看清循环本身，这里用仓库自带的测试模型 `DeterministicModel`（位于 `src/minisweagent/models/test_models.py`）：它不联网，只是按你写好的 `outputs=[...]` 列表，每次被调用时按顺序吐出一条预设回复；辅助函数 `make_output(正文, 命令列表, cost=花费)` 用来组装每一条模拟回复。

这里提前给测试模型写好两轮回复：

- 第 1 轮返回：`"先看当前目录"`，命令为 `pwd`；
- 第 2 轮返回：`"交卷完成"`，命令为 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 和 `echo 'All done!'`。
  - `echo` 是终端命令，作用是把后面的文字原样打印出来；
  - `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 是 `mini-swe-agent` 约定的暗号：只要命令成功执行，且输出的第一行正好是这串大写英文，框架就认为任务结束，并把后面剩下的输出当成最终交卷内容。

在已安装 `mini-swe-agent` 的 Python 环境中运行下面命令（若使用 `uv` 或虚拟环境，把 `python` 换成 `uv run python` 或你的解释器路径即可）：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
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

### 命令和代码里的写法说明

- **`MSWEA_SILENT_STARTUP=1`**：写在命令最前面，表示“仅对这一次运行临时设置环境变量”。`mini-swe-agent` 在被导入时默认会打印版本号、全局配置文件路径，以及限额提醒（见 `src/minisweagent/__init__.py` 和 `src/minisweagent/models/__init__.py`）。把它设为 `1` 可以屏蔽这些启动横幅，让终端只保留脚本本身的输出。
- **`python - <<'PY'` 到最后的 `PY`**：这是终端的 Here-Document（多行输入）语法，用来直接运行多行 Python 代码而不用专门新建 `.py` 文件：
  - `-` 告诉 `python` 从标准输入读取代码，而不是从文件读取；
  - `<<'PY'` 表示“把下面直到单独一行 `PY` 为止的所有内容传给 `python`”；
  - 给 `'PY'` 加上单引号，能防止终端提前把里面的 `$` 或反斜杠当作 shell 变量/转义符处理。
- **`"...\n..."`**：`\n` 表示换行，所以第 2 轮里的字符串等价于依次执行两行命令。
- **`system_template` 与 `instance_template`**：两段字符串模板。`instance_template` 中的 `{{task}}` 是 Jinja 模板占位符，会在调用 `agent.run("...")` 时被自动替换成具体的任务文字。
- **`f"... {m['content']!r}"`**：Python 的格式化字符串，`:9s` 让 `role` 占满 9 个字符宽度方便对齐；`!r` 用原始带引号的形式打印字符串（这样里面的 `\n` 会显示成 `\n`，不会真的换行打乱格式）。

运行后输出共 6 条消息（`[0]` 到 `[5]`），其中 `pwd` 会打印你实际运行时的工作目录路径（下面用 `/path/to/your/cwd` 代替，`cwd` 即 current working directory，当前工作目录）：

```text
最终结果: {'exit_status': 'Submitted', 'submission': 'All done!\n'}
[0] role=system    | content='You are a helpful coding assistant.' | extra={}
[1] role=user      | content='Task: 看看当前在哪个文件夹' | extra={}
[2] role=assistant | content='先看当前目录' | extra={'actions': [{'command': 'pwd'}], 'cost': 0.01, 'timestamp': ...}
[3] role=user      | content='<returncode>0</returncode>\n<output>\n/path/to/your/cwd\n</output>' | extra={'raw_output': '/path/to/your/cwd\n', 'returncode': 0, 'timestamp': ..., 'exception_info': ''}
[4] role=assistant | content='交卷完成' | extra={'actions': [{'command': "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'"}], 'cost': 0.01, 'timestamp': ...}
[5] role=exit      | content='All done!\n' | extra={'exit_status': 'Submitted', 'submission': 'All done!\n'}
```

`[3]` 的 `extra` 里还有几个自动附带的字段：`raw_output` 是命令最原始的输出文本，`timestamp` 是记录时间的时间戳，`exception_info` 是执行出错时的异常信息（正常时为空字符串 `''`）。

---

## 4. 一步步看这 6 条消息怎么生成的

对照 `src/minisweagent/agents/default.py`（`DefaultAgent.run` / `step` / `query` / `execute_actions`），整个过程按顺序发生：

### 初始化
调用 `agent.run("看看当前在哪个文件夹")` 后，`DefaultAgent` 先往 `self.messages` 写入两条消息：
- **`[0]`**：用 `system_template` 生成的系统消息；
- **`[1]`**：把 `"看看当前在哪个文件夹"` 填入 `instance_template` 的 `{{task}}` 后生成的用户消息。

### 第 1 轮循环（`step()`）
1. **调用模型（`self.query()`）**：把 `[0, 1]` 传给 `model.query()`，拿到 `[2] role="assistant"`，追加进 `self.messages`，并把 `extra['cost']` 累加到 `self.cost`。
2. **执行命令（`self.execute_actions()`）**：取出 `[2]` 的 `extra['actions']`，调用 `LocalEnvironment.execute()` 在本机运行 `pwd`。命令返回路径和退出码 `returncode = 0`。
3. **写回结果**：`model.format_observation_messages()` 把输出和退出码拼成 `<returncode>0</returncode>...`，作为 **`[3] role="user"`** 追加进 `self.messages`。
   > 这里用的是纯文本测试模型，没有独立工具消息类型，所以终端结果用 `role="user"` 传回模型。真实模型默认使用原生 `tool_calls`（大模型自带的结构化工具调用接口），那时返回结果的角色会是 `"tool"`，第 2 课会展开讲。
4. **判断结束**：`run()` 检查最后一条消息的 `role` 是否为 `"exit"`。此时 `[3]` 是 `"user"`，继续下一轮。

### 第 2 轮循环（`step()`）
1. **再次调用模型（`self.query()`）**：模型这次看到 `[0, 1, 2, 3]`，返回 **`[4] role="assistant"`**，准备执行提交命令。`[4]` 先被加入 `self.messages`。
2. **检测结束条件（`self.execute_actions()`）**：`LocalEnvironment.execute()` 运行命令后，调用 `LocalEnvironment._check_finished()`（位于 `src/minisweagent/environments/local.py`）。它检查两个条件：
   - 输出第一行去掉首尾空白后是否为 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`；
   - `returncode` 是否等于 `0`。
   两个条件都满足，于是把后面的内容 `'All done!\n'` 记为 `submission`，并执行 `raise Submitted(...)`（在 Python 中主动“抛出异常”）。这个异常里携带了一条 `role="exit"` 的消息。
3. **异常中断与退出**：抛出异常会立刻打断 `execute_actions()`，所以这一步不会再生成 `role="user"` 的观察消息。外层 `run()` 里的 `except InterruptAgentFlow as e:`（“捕获异常”）接住它，把异常带着的消息放进 `self.messages`——即 **`[5] role="exit"`**。随后循环条件满足，退出循环，`agent.run()` 返回 `[5]` 的 `extra` 字典。

---

## 5. 对应到 `DefaultAgent` 控制流

官方 `docs/advanced/control_flow.md` 里的核心结构，去掉次要分支后就是这几行：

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

代码里的几个关键写法：
- **`*e.messages`**：`*` 把异常里带着的消息列表拆成单个参数，依次传给 `add_messages`。
- **`self.messages[-1].get("role") == "exit"`**：`[-1]` 取列表的最后一条消息，`.get("role")` 读取它的角色；当最后一条变成 `"exit"` 时，执行 `break` 跳出 `while True` 死循环。

用继承自 `InterruptAgentFlow`（`src/minisweagent/exceptions.py`）的异常来控制停机，比层层传递状态标志位更直接：`LocalEnvironment` 或 `query()` 发现需要中断时直接把消息放进异常抛出，最外层统一收尾。

---

## 6. 改一行试试：命令失败时会怎样

如果命令虽然打印了 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`，但退出码是非 `0`，`_check_finished()` 不会触发 `Submitted`。

下面把第 2 步命令改成 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && false`：
- `false` 是终端里一个“永远执行失败”的内置命令，什么都不打印，直接返回退出码 `1`；
- `A && B` 表示“先运行 `A`，只有 `A` 成功（退出码为 `0`）时才继续运行 `B`”。合起来的效果是：先打印出暗号，再紧接着让整条命令以退出码 `1` 失败退出。

然后我们加上第 3 步重新提交，看看循环会不会继续：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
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

## 7. 亲手构建一个最小 Agent 循环

光看懂 `DefaultAgent` 还不够，这一节我们不导入 `mini-swe-agent` 的任何类，只用 Python 自带的标准库，亲手写出一个约 45 行的最小 Agent 循环（思路对应 `minimal-agent.com` 的 50 行原型）。

### 第一步：拆出要写的 3 个部分

1. **结束异常 `Submitted` 和模拟模型 `FakeModel`**：一个负责带出退出消息，一个按顺序返回预设的 `assistant` 回复。
2. **命令执行函数 `execute_command`**：在本地终端运行命令；如果退出码为 `0` 且输出第一行是 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`，就抛出 `Submitted`。
3. **主循环 `run_agent`**：初始化对话记录，用 `while True` 反复“问模型 → 执行命令 → 把结果写回 `messages`”，直到最后一条消息的 `role` 变成 `"exit"`。

### 第二步：补全下面的核心骨架

先新建一个文件 `s01_minimal_loop.py`，把下面骨架抄进去，试着自己补全标注了 `# TODO` 的 3 处（补完前先不要看下一小节的完整答案）：

```python
import subprocess


class Submitted(Exception):
    def __init__(self, exit_message: dict):
        self.exit_message = exit_message


class FakeModel:
    def __init__(self, replies: list[dict]):
        self.replies = replies
        self.step = 0

    def query(self, messages: list[dict]) -> dict:
        # 真实模型会去掉消息里的 extra 再发给云端接口；这里直接按顺序取预设回复
        reply = self.replies[self.step]
        self.step += 1
        return reply


def execute_command(command: str) -> str:
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    lines = result.stdout.splitlines()
    if result.returncode == 0 and lines and lines[0].strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT":
        submission = "\n".join(lines[1:])
        # TODO 1：抛出 Submitted 异常，里面传入一条 role="exit" 的消息字典
        pass
    return f"<returncode>{result.returncode}</returncode>\n<output>\n{result.stdout}</output>"


def run_agent(model: FakeModel, task: str) -> list[dict]:
    messages = [
        {"role": "system", "content": "You are a helpful coding assistant."},
        {"role": "user", "content": f"Task: {task}"},
    ]
    while True:
        try:
            # TODO 2：调用 model.query(messages) 拿到回复并加入 messages，
            # 再取出 assistant_msg["extra"]["command"] 交给 execute_command 执行，
            # 最后把返回的观察文本包装成 {"role": "user", "content": ...} 加入 messages
            pass
        except Submitted as e:
            messages.append(e.exit_message)
        # TODO 3：当 messages 最后一条的 role 是 "exit" 时跳出循环
    return messages
```

这里用到的新语法与标准库含义如下：

- **`import subprocess` 与 `subprocess.run(...)`**：`subprocess` 是 Python 自带的“子进程”标准库，用来在代码里启动终端执行命令。
  - `shell=True`：把字符串交给系统 shell（如 bash）执行；
  - `capture_output=True`：捕获命令的输出存进 `result.stdout`，不直接刷屏；
  - `text=True`：直接按普通字符串返回输出，而不是原始字节。
- **`class Submitted(Exception):` 与 `__init__(self, ...)`**：定义一个继承自 Python 内置 `Exception`（异常基类）的新类，这样才能用 `raise` 抛出、用 `except` 接住；`__init__` 在创建异常对象时自动运行，`self` 代表当前这个对象本身，`self.exit_message = exit_message` 把退出消息挂在对象上带出去。
- **`splitlines()`、`.strip()` 与 `"\n".join(lines[1:])`**：`splitlines()` 按换行把多行输出拆成列表；`strip()` 去掉首尾空白；`lines[1:]` 取第 1 行之后的所有剩余行，再用 `"\n".join(...)` 拼回文本。
- **`pass`**：Python 里的占位关键字，表示“这里先什么都不做”，等你把 `# TODO` 替换成真实代码。
- **`messages.append(...)`**：往列表末尾追加一条新元素。

### 第三步：核对完整代码并运行自检

把你写的 `s01_minimal_loop.py` 补上底部的两段 `assert`（断言检查：条件成立时安静通过，不成立时立刻报错），或者直接对照下面完整版本运行 `python s01_minimal_loop.py`（若使用 `uv` 或虚拟环境，把 `python` 换成 `uv run python` 或你的解释器路径）：

```python
import subprocess


class Submitted(Exception):
    def __init__(self, exit_message: dict):
        self.exit_message = exit_message


class FakeModel:
    def __init__(self, replies: list[dict]):
        self.replies = replies
        self.step = 0

    def query(self, messages: list[dict]) -> dict:
        reply = self.replies[self.step]
        self.step += 1
        return reply


def execute_command(command: str) -> str:
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    lines = result.stdout.splitlines()
    if result.returncode == 0 and lines and lines[0].strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT":
        submission = "\n".join(lines[1:])
        raise Submitted({
            "role": "exit",
            "content": submission,
            "extra": {"exit_status": "Submitted", "submission": submission},
        })
    return f"<returncode>{result.returncode}</returncode>\n<output>\n{result.stdout}</output>"


def run_agent(model: FakeModel, task: str) -> list[dict]:
    messages = [
        {"role": "system", "content": "You are a helpful coding assistant."},
        {"role": "user", "content": f"Task: {task}"},
    ]
    while True:
        try:
            assistant_msg = model.query(messages)
            messages.append(assistant_msg)
            observation = execute_command(assistant_msg["extra"]["command"])
            messages.append({"role": "user", "content": observation})
        except Submitted as e:
            messages.append(e.exit_message)
        if messages[-1].get("role") == "exit":
            break
    return messages


# 自检 1：2 步正常结束
m1 = FakeModel([
    {"role": "assistant", "content": "先看当前目录", "extra": {"command": "pwd"}},
    {"role": "assistant", "content": "交卷完成", "extra": {"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'"}},
])
msgs1 = run_agent(m1, "看看当前在哪个文件夹")
assert len(msgs1) == 6
assert msgs1[-1]["role"] == "exit"
assert msgs1[-1]["content"] == "All done!"

# 自检 2：第 2 步退出码非 0 不结束，第 3 步恢复交卷
m2 = FakeModel([
    {"role": "assistant", "content": "先看当前目录", "extra": {"command": "pwd"}},
    {"role": "assistant", "content": "尝试交卷但失败", "extra": {"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && false"}},
    {"role": "assistant", "content": "重新交卷", "extra": {"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'Recovered!'"}},
])
msgs2 = run_agent(m2, "看看当前在哪个文件夹")
assert len(msgs2) == 8
assert "<returncode>1</returncode>" in msgs2[5]["content"]
assert msgs2[-1] == {"role": "exit", "content": "Recovered!", "extra": {"exit_status": "Submitted", "submission": "Recovered!"}}

print("ALL_PASS")
for i, m in enumerate(msgs1):
    print(f"[{i}] role={m['role']:9s} | content={m['content']!r}")
```

终端看到第一行打印 `ALL_PASS` 并输出 `[0]` 到 `[5]` 共 6 条消息，就说明你亲手写出的最小 Agent 循环已经跑通了。

---

## 8. 小练习

1. 如果 `messages` 最后一条是 `role="user"`，循环下一轮会做什么？最后一条变成什么 `role` 时循环才会 `break`？
2. `extra` 里保存了 `actions`、`cost`、`returncode` 等字段，这些字段会原样发给大模型吗？
3. 在你写的 `s01_minimal_loop.py` 里，如果模型最多只允许跑 3 步（类似 `DefaultAgent` 的 `step_limit`），应该加在 `run_agent` 的哪一行前面？
