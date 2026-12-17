---
title: 01 · 最小 Agent 循环
date: 2026-12-16
tags: [AI, Agent, mini-swe-agent, 第1课, control_flow]
aliases: []
---

# 第 1 课：最小 Agent 循环

> 参考资料：[`minimal-agent.com`](https://minimal-agent.com/#our-first-prototype-in-50-lines) · `docs/advanced/control_flow.md`

## 1. 为什么需要一个循环

大模型本身只能接收文字、输出文字，不能直接打开你电脑上的终端执行命令。

如果不用循环，你每次都得充当“人工传话筒”：问一次模型 → 模型说“我想运行 `pwd`” → 你自己在终端敲 `pwd` → 把结果复制回对话框 → 再问模型下一步。

Coding Agent 做的事，就是在模型外面套一个 `while` 循环（不断重复执行同一套步骤，直到满足退出条件），替模型把“跑命令 + 传回结果”自动化：

1. 把目前的对话记录发给模型；
2. 模型回复接下来想执行的终端命令（例如 `pwd`，意思是“打印当前工作目录路径”）；
3. 程序在本地的 bash（最常见的命令行解释器，用来接收并执行终端命令）里运行这条命令，拿到输出；
4. 把输出放回对话记录，再发给模型；
5. 重复上面的过程，直到满足结束信号。

这一课我们**先不急着看完整框架**，而是按“先造出 3 个小零件（每造一个就单独跑通） → 再把它们放进一个 `while` 循环串起来 → 最后对照 `mini-swe-agent` 真实源码”的顺序走一遍。

---

## 2. 先造出 3 个小零件

### 零件 1：对话记录 `messages` 和模型 `FakeModel`

在代码里，模型每次拿到的“上下文”，是一个 Python 列表（`list`，按顺序存放多项数据），通常叫 `messages`。列表里的每一条消息都是一个字典（`dict`，由“键: 值”组成的结构）：

```python
{
    "role": "assistant",          # 这条消息是谁发的
    "content": "先看当前目录",     # 消息正文
    "extra": { ... }              # 给程序自己用的附加数据
}
```

- **`role`**：消息来源。常见的有 `"system"`（开头的规则说明）、`"user"`（用户输入，纯文本模式下也用来把终端结果传给模型）、`"assistant"`（模型回复）、`"exit"`（框架内部用来标记运行结束）。
- **`content`**：消息的文本内容。
- **`extra`**：程序自己记录的内部字段（比如要执行的命令、花费 `cost`、命令退出码 `returncode`、结束原因 `exit_status`）。请求真实大模型前会去掉 `extra`，模型只看 `role` 和 `content`。

连真实大模型需要网络和 API Key（调用云端模型服务的付费密钥）。为了先看清循环本身，我们手写一个最简单的离线模拟模型 `FakeModel`：不管你传什么 `messages`，它只按顺序返回你提前写好的 `assistant` 回复。

在终端运行下面这段代码，单独测试“向模型问一轮”（若使用 `uv` 或虚拟环境，把 `python` 换成 `uv run python` 或你的解释器路径即可）：

```bash
python - <<'PY'
class FakeModel:
    def __init__(self, replies: list[dict]):
        self.replies = replies
        self.step = 0

    def query(self, messages: list[dict]) -> dict:
        # 真实模型会去掉消息里的 extra 再发给云端接口；这里按顺序取预设回复
        reply = self.replies[self.step]
        self.step += 1
        return reply


model = FakeModel([
    {"role": "assistant", "content": "先看当前目录", "extra": {"command": "pwd"}},
])
messages = [
    {"role": "system", "content": "You are a helpful coding assistant."},
    {"role": "user", "content": "Task: 看看当前在哪个文件夹"},
]
print(model.query(messages))
PY
```

> **这里的新写法说明**：
> - **`python - <<'PY'` 到最后的 `PY`**：终端的 Here-Document（多行输入）语法，不用新建 `.py` 文件就能直接运行多行 Python 代码。`-` 让 `python` 从标准输入读代码；`<<'PY'` 把到单独一行 `PY` 为止的内容传入；`'PY'` 加单引号防止终端提前展开 `$` 或反斜杠。
> - **`class FakeModel:` 与 `def __init__(self, ...):`**：定义一个叫 `FakeModel` 的类；`__init__` 在创建对象时自动执行，`self` 代表当前这个对象本身，用来把 `replies` 和计数器 `step` 存到对象身上。

运行后会打印一条字典，说明“问一次模型”这个零件已经能工作了：模型回复“先看当前目录”，并把想执行的命令 `pwd` 放进了 `extra["command"]`。

---

### 零件 2：命令执行器 `execute_command`

拿到模型想跑的命令 `"pwd"` 后，需要第二个零件替它在电脑上真正执行，并把结果包装成模型能看懂的字符串。

我们用 Python 自带的标准库 `subprocess` 来执行终端命令，并运行一次看看输出：

```bash
python - <<'PY'
import subprocess


def execute_command(command: str) -> str:
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    return f"<returncode>{result.returncode}</returncode>\n<output>\n{result.stdout}</output>"


print(execute_command("pwd"))
PY
```

> **这里的新写法说明**：
> - **`import subprocess` 与 `subprocess.run(...)`**：`subprocess` 是 Python 自带的“子进程”标准库，用来在代码里启动终端运行命令。
>   - `shell=True`：把字符串当成终端命令交给系统 shell（如 bash）执行；
>   - `capture_output=True`：拦截命令输出存进 `result.stdout`，不直接打印到屏幕；
>   - `text=True`：把输出直接转成普通字符串（而不是原始字节）。
> - **`result.returncode`**：命令退出码（终端约定：`0` 表示执行成功，非 `0` 表示失败）。
> - **`f"..."` 与 `\n`**：`f"..."` 是格式化字符串，会把 `{...}` 里的变量值直接填进文本；`\n` 表示换行。

运行后会打印类似下面的内容（路径取决于你当前的终端目录）：

```text
<returncode>0</returncode>
<output>
/path/to/your/cwd
</output>
```

---

### 零件 3：交卷暗号与 `Submitted` 结束异常

有了模型和执行器，还缺最后一个关键零件：**循环什么时候停下来？**

`mini-swe-agent` 与模型约定了一个结束暗号：只要命令**成功执行（`returncode == 0`）**，且**输出第一行正好是 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`**，就表示任务结束，后面剩下的行就是最终交卷内容。

当 `execute_command` 检测到这个暗号时，我们不层层返回真假标志，而是直接抛出一个自定义异常 `Submitted`，把要写入 `messages` 的 `role="exit"` 消息直接甩给最外层。先单独运行测试一下这个机制：

```bash
python - <<'PY'
import subprocess


class Submitted(Exception):
    def __init__(self, exit_message: dict):
        self.exit_message = exit_message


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


try:
    execute_command("echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'")
except Submitted as e:
    print("捕获到结束信号:", e.exit_message)
PY
```

> **这里的新写法说明**：
> - **`echo`**：终端命令，把后面的文字原样打印出来。两行 `echo` 之间用 `\n` 隔开，表示先打印暗号，再打印正文 `'All done!'`。
> - **`class Submitted(Exception):`**：定义一个继承自 Python 内置 `Exception`（异常基类）的异常类。只有继承了 `Exception`，才能在函数里用 `raise` 抛出、在外面用 `try / except` 接住。
> - **`splitlines()`、`.strip()`、`"\n".join(lines[1:])`**：`splitlines()` 按换行把多行输出拆成列表；`strip()` 去掉首尾空白；`lines[1:]` 取第 1 行之后的所有剩余行，再用 `"\n".join(...)` 拼回字符串。

运行后会打印 `捕获到结束信号: {'role': 'exit', 'content': 'All done!', ...}`，说明只要命令成功且第一行喊出暗号，就能立刻把结果打包成 `role="exit"` 抛出来。

---

## 3. 把 3 个零件组装成最小 Agent 循环

现在你手里已经有 3 个亲手跑通的零件了：
1. `FakeModel`（收到 `messages`，吐出带命令的 `assistant` 消息）；
2. `execute_command`（运行命令，返回 `<returncode>...</returncode>` 观察文本）；
3. `Submitted`（发现交卷暗号时直接抛出 `role="exit"` 消息）。

最后一步，只需要写一个十几行的 `run_agent(model, task)` 函数，用 `while True` 把它们串在一起：

1. 先往 `messages` 放两条初始消息（`system` 规则和 `user` 任务）；
2. 进循环：`try:` 调 `model.query(messages)` 拿到回复并追加 → 取出命令交给 `execute_command` → 把返回值包装成 `role="user"` 追加进 `messages`；
3. 如果 `execute_command` 抛出了 `Submitted`，`except Submitted as e:` 接住它，把 `e.exit_message` 追加进 `messages`；
4. 检查 `messages[-1].get("role") == "exit"`，成立就 `break` 跳出循环。

新建一个文件 `s01_minimal_loop.py`，把上面的 3 个零件和 `run_agent` 拼在一起，并用底部的两段 `assert`（断言检查：条件成立安静通过，不成立立刻报错）自检。运行 `python s01_minimal_loop.py`：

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

> **这里的新写法说明**：
> - **`messages.append(...)`**：往列表末尾添加一条新元素。
> - **`messages[-1].get("role") == "exit"`**：`[-1]` 取列表最后一条消息，`.get("role")` 读取它的角色；当最后一条变成 `"exit"` 时，用 `break` 跳出 `while True`。
> - **`echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && false`**：`false` 是终端里“永远执行失败”的内置命令（直接返回退出码 `1`）；`A && B` 表示只有 `A` 成功时才执行 `B`。合起来会打印暗号但整条命令以退出码 `1` 失败，于是不会误触发 `Submitted`，而是把 `<returncode>1</returncode>` 写回 `messages` 让第 3 步继续跑。
> - **`{m['role']:9s}` 与 `{m['content']!r}`**：`:9s` 让 `role` 占满 9 个字符宽度方便对齐；`!r` 用带引号的原始形式打印字符串（这样里面的 `\n` 会显示成 `\n`，不会真换行打乱排版）。

运行后终端打印如下（第 2 轮因为触发了 `Submitted` 异常，直接跳过写 `"user"` 消息的步骤，追加 `[5] role=exit` 后退出循环）：

```text
ALL_PASS
[0] role=system    | content='You are a helpful coding assistant.'
[1] role=user      | content='Task: 看看当前在哪个文件夹'
[2] role=assistant | content='先看当前目录'
[3] role=user      | content='<returncode>0</returncode>\n<output>\n/path/to/your/cwd\n</output>'
[4] role=assistant | content='交卷完成'
[5] role=exit      | content='All done!'
```

---

## 4. 把你写的代码对应到 `mini-swe-agent` 真实源码

回头看仓库里的真实实现，你会发现它和你刚才亲手拼出来的 `s01_minimal_loop.py` 结构完全一致，只是把每个零件拆进了单独的文件：

| 你刚才写的零件 | `mini-swe-agent` 真实对应物 | 所在文件 |
| :--- | :--- | :--- |
| `FakeModel` | `DeterministicModel`（离线测试） / `LitellmModel`（连真模型） | `src/minisweagent/models/test_models.py` |
| `execute_command` | `LocalEnvironment.execute()` 与 `_check_finished()` | `src/minisweagent/environments/local.py` |
| `Submitted` | `InterruptAgentFlow` 异常家族（还有 `LimitsExceeded`、`TimeExceeded` 等） | `src/minisweagent/exceptions.py` |
| `run_agent` | `DefaultAgent.run()` / `step()` / `query()` / `execute_actions()` | `src/minisweagent/agents/default.py` |

官方 `docs/advanced/control_flow.md` 里画出的核心控制流，去掉次要分支后正是你刚写的那个循环：

```python
while True:
    try:
        message = self.query()          # 1. 问模型，写入 assistant 消息
        self.execute_actions(message)   # 2. 执行命令，写入结果（满足提交条件时抛 Submitted）
    except InterruptAgentFlow as e:     # 统一接住 Submitted / LimitsExceeded 等流程异常
        self.add_messages(*e.messages)  # * 把异常里带着的消息列表拆开逐条传入
    if self.messages[-1].get("role") == "exit":
        break
```

现在再运行一次 `mini-swe-agent` 自带的 `DefaultAgent + DeterministicModel + LocalEnvironment`，就能一眼看懂每条输出是怎么来的（若使用 `uv` 或虚拟环境，把 `python` 换成 `uv run python` 或你的解释器路径）：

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

> **这里的新写法说明**：
> - **`MSWEA_SILENT_STARTUP=1`**：写在命令最前面，表示“仅对这一次运行临时设置环境变量”。对照 `src/minisweagent/__init__.py` 和 `src/minisweagent/models/__init__.py`，未设置它时导入 `mini-swe-agent` 会打印版本号、v2 迁移链接、全局配置文件路径，以及（设置限额时的）全局花费/调用上限提示；设为 `1` 可屏蔽这些启动横幅，让输出更干净。
> - **`make_output(正文, 命令列表, cost=花费)`**：测试模块提供的辅助函数，用来快速构造一条模拟的模型输出。
> - **`system_template` 与 `instance_template`**：两段字符串模板。`{{task}}` 是 Jinja 模板占位符，会在调用 `agent.run("...")` 时被替换成传入的任务文本。

输出如下（真实工作目录用 `/path/to/your/cwd` 表示，`cwd` 即 current working directory，当前工作目录）：

```text
最终结果: {'exit_status': 'Submitted', 'submission': 'All done!\n'}
[0] role=system    | content='You are a helpful coding assistant.' | extra={}
[1] role=user      | content='Task: 看看当前在哪个文件夹' | extra={}
[2] role=assistant | content='先看当前目录' | extra={'actions': [{'command': 'pwd'}], 'cost': 0.01, 'timestamp': ...}
[3] role=user      | content='<returncode>0</returncode>\n<output>\n/path/to/your/cwd\n</output>' | extra={'raw_output': '/path/to/your/cwd\n', 'returncode': 0, 'timestamp': ..., 'exception_info': ''}
[4] role=assistant | content='交卷完成' | extra={'actions': [{'command': "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'"}], 'cost': 0.01, 'timestamp': ...}
[5] role=exit      | content='All done!\n' | extra={'exit_status': 'Submitted', 'submission': 'All done!\n'}
```

和你的 `s01_minimal_loop.py` 相比，真实框架只多了两处细微差别：
1. `[3]` 的 `extra` 里多记了 `raw_output`（命令原始输出）、`timestamp`（时间戳）和 `exception_info`（异常信息，正常时为空字符串 `''`）。
2. 这里用的 `DeterministicModel` 是纯文本模式，所以观察结果用 `role="user"` 写回；真实大模型默认开启原生 `tool_calls`（结构化工具调用接口），那时返回结果的角色会是 `"tool"`，第 2 课会展开。

---

## 5. 小练习

1. 在你写的 `s01_minimal_loop.py` 里，如果 `messages` 最后一条是 `role="user"`，循环下一轮会做什么？最后一条变成什么 `role` 时才会 `break`？
2. `extra` 里保存了 `actions`、`cost`、`returncode` 等字段，请求真实大模型时会原样发过去吗？
3. 在 `s01_minimal_loop.py` 的 `run_agent` 里，如果只想让模型最多跑 2 步就强制停止（模拟 `DefaultAgent` 的 `step_limit`），应该在循环里哪个位置加计数判断？
