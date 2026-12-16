---
title: 01 · 零基础慢步走通最小 Agent 循环
date: 2026-12-16
tags: [AI, Agent, mini-swe-agent, 第1课, control_flow]
aliases: []
---

# 第 1 课 · 零基础慢步走通最小 Agent 循环

> **参考教材**：[`minimal-agent.com`](https://minimal-agent.com/#our-first-prototype-in-50-lines) + 官方文档 [`docs/advanced/control_flow.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/control_flow.md)
> **阅读方式**：这一课**不默认你懂任何 Agent 黑话，也不急着讲 v1/v2 历史包袱**。我们就做一件事——拿一个只有 **2 步**的小例子，按时间顺序慢动作走完一局，亲眼看懂「模型说一句 → 电脑跑一下 → 结果喂回去 → 怎么才算结束」。

---

## 一、先把最底层的画面想清楚：Agent 到底在干嘛？

如果只用纯聊天界面问大模型：“帮我看看当前在哪个文件夹？”
大模型**做不到**——因为它只是一段运行在服务器上的文本模型，**没有手，碰不到你的电脑终端**。

所谓 Coding Agent，本质上就是我们在大模型旁边写了一个简单的 Python `while` 循环，给它配了一双“手”：

1. **递本子（问模型）**：把到目前为止的聊天记录，全部发给大模型；
2. **模型写命令**：大模型回复“我打算运行 `pwd`”；
3. **代它敲键盘（执行）**：Python 在你本机真的执行 `pwd`，拿到终端返回的结果；
4. **记回本子（再问模型）**：把终端输出的结果，当作下一句话记进聊天记录里，再回到第 1 步发给大模型；
5. **喊停交卷**：直到某一次命令输出里出现了“交卷暗号”，循环才停下来。

在 `mini-swe-agent` 里，这三件事分别交给了三个很小的角色（就像你在官网 [`minimal-agent.com`](https://minimal-agent.com/) 看到的拆分）：
- **`Model`**（脑子）：负责跟大模型对话、决定下一步要跑什么命令；
- **`Environment`**（手）：负责真的在本地（或容器里）执行 bash 命令；
- **`Agent`**（传话筒 + 裁判）：握着聊天记录本，一轮一轮把脑子和手串起来，决定什么时候继续、什么时候停。

---

## 二、运行代码前，先认识“聊天记录本” `messages` 长啥样

在 Python 代码里，聊天记录本就是一个普通的列表 `messages: list[dict]`，里面每一条元素都是一个字典（`dict`）。你只需要先记住它最关键的 **3 个字段**：

```python
{
    "role": "assistant",          # 1. 这句话是谁说的？
    "content": "先看当前目录",     # 2. 具体说了什么文本？
    "extra": { ... }              # 3. 框架贴在消息背面的“便利贴”（记录细节数据）
}
```

逐个解释一下，完全不用死记：
1. **`role`（说话人角色）**：大模型聊天接口只认几种固定身份：
   - `"system"`：开场给模型立的规矩（“你是一个编程助手……”）；
   - `"user"`：用户提的需求；
   - `"assistant"`：大模型自己的回复；
   - `"exit"`：不是发给大模型的，是 `mini-swe-agent` 自己约定用来**标记“本局结束了”**的收尾消息。
2. **`content`（正文内容）**：真正放进对话里给模型看（或模型说出来）的文字。
3. **`extra`（程序内部便利贴）**：
   - 大模型只需要看 `role` 和 `content`，**并不需要知道**“这步花了 0.01 美元”、“这条命令的退出码是不是 0”。
   - 所以 `mini-swe-agent` 把这些**给程序自己用的信息**（比如解析出来的命令 `actions`、花费 `cost`、命令退出码 `returncode`、结束状态 `exit_status`）全贴在 `extra` 里。发给大模型 API 前，框架会把 `extra` 撕掉，只发纯聊天内容。

---

## 三、动手跑一个只有 2 步的最小实验（不花钱、不联网）

为了让每一行都能看得清清楚楚，我们不用真实大模型（省掉 API Key 和网络等待），而是用仓库自带的**脚本替身** [`DeterministicModel`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/models/test_models.py#L104-L130)——你可以把它理解成“提前写好两句台词的假模型”：
- 第 1 轮它固定说：`先看当前目录`，要执行的命令是 `pwd`；
- 第 2 轮它固定说：`交卷完成`，要执行的命令是 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 加上 `echo 'All done!'`。

在仓库根目录直接复制运行这段代码：

```bash
cd /Users/comet/WorkSpace/Project/Python/mini-swe-agent
MSWEA_SILENT_STARTUP=1 .venv/bin/python - <<'PY'
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.test_models import DeterministicModel, make_output

# 1. 准备“脑子”（假模型：提前写好 2 轮回复）
model = DeterministicModel(outputs=[
    make_output("先看当前目录", [{"command": "pwd"}], cost=0.01),
    make_output("交卷完成", [{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'"}], cost=0.01),
])

# 2. 组装 Agent = 脑子(model) + 手(LocalEnvironment) + 开场提示词
agent = DefaultAgent(
    model,
    LocalEnvironment(),
    system_template="You are a helpful coding assistant.",
    instance_template="Task: {{task}}",
)

# 3. 跑起来，把每一条聊天记录完整打印出来
result = agent.run("看看当前在哪个文件夹")
print("最终结果:", result)
for i, m in enumerate(agent.messages):
    print(f"[{i}] role={m['role']:9s} | content={m['content']!r} | extra={m.get('extra', {})}")
PY
```

你会看到完全一致的输出（一共只有 6 条消息 `[0]` ~ `[5]`）：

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

## 四、慢动作回放：这 6 条消息是怎么一条条长出来的？

把上面的输出和 [`src/minisweagent/agents/default.py`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/agents/default.py#L88-L157) 对着看，按时间顺序走一遍，没有任何魔法：

### 阶段 0：开场发卷（还没进循环）
一调用 `agent.run("看看当前在哪个文件夹")`，`DefaultAgent` 先往 `self.messages` 里放入两条初始消息：
- **`[0]`**：`system_template` 渲染后的系统指令；
- **`[1]`**：`instance_template` 把 `{{task}}` 替换成 `"看看当前在哪个文件夹"` 后的任务消息。

### 第 1 轮循环：`step()` = 问一次 + 跑一次
1. **问模型（`self.query()`）**：
   - 把目前的 `[0, 1]` 交给 `self.model.query(self.messages)`；
   - 模型吐出 **`[2] role="assistant"`**（正文是 `'先看当前目录'`，便利贴 `extra['actions']` 里装着 `[{'command': 'pwd'}]`）；
   - `DefaultAgent` 把 `[2]` 追加进 `self.messages`，同时把便利贴里的 `cost`（`0.01`）加到 `self.cost` 上。
2. **执行命令（`self.execute_actions()`）**：
   - 取出 `[2]` 的便利贴 `extra['actions']`，把 `{'command': 'pwd'}` 交给 `LocalEnvironment.execute()`；
   - 本地终端真的执行了 `pwd`，拿到输出 `/Users/comet/WorkSpace/Project/Python/mini-swe-agent\n`，以及退出码 `returncode = 0`（在终端里，**`0` 代表成功，非 `0` 代表失败**，它是整数，不是布尔值）；
   - 接着调用 `model.format_observation_messages(...)`，把刚刚的退出码和输出拼成一段文字 `<returncode>0</returncode>\n<output>...</output>`，包装成 **`[3] role="user"`** 追加进 `self.messages`。
   > **新手常见疑惑：为什么终端执行结果也是 `role="user"`？**
   > 因为我们这里用的测试模型走的是**纯文本对话模式**，对话历史里没有“工具返回结果”这个角色，只能借用 `user` 的嘴把终端输出读给模型听。（在后面第 2 课看真实大模型默认的 `tool_calls` 模式时，你会看到它改成了 `role="tool"`。）
3. **检查是否结束**：
   - 循环末尾检查：`if self.messages[-1].get("role") == "exit": break`；
   - 现在最后一条 `[3]` 的 `role` 是 `"user"`，**不是 `"exit"`**，所以继续第 2 轮！

### 第 2 轮循环：为什么第 `[4]` 条之后没有 `[5] user`，直接变成了 `[5] exit`？
1. **再问模型（`self.query()`）**：
   - 这回模型看到了 `[0, 1, 2, 3]`（包含上一轮 `pwd` 的真实结果！）；
   - 模型决定交卷，吐出 **`[4] role="assistant"`**，它的 `extra['actions']` 是命令 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 'All done!'`；
   - `[4]` 照常被加进 `self.messages`。
2. **执行命令并触发“交卷暗号”（`self.execute_actions()`）**：
   - `LocalEnvironment.execute()` 在本机跑了这条 `echo` 命令，终端输出两行字，第一行刚好是 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`，第二行是 `All done!`，退出码 `returncode = 0`；
   - 命令一跑完，[`LocalEnvironment._check_finished()`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/environments/local.py#L45-L56) 会检查输出：
     - 第一行是不是 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`？**是！**
     - 退出码 `returncode` 是不是 `0`？**是！**
   - 于是它立刻把第二行开始的内容当成最终答案 `submission = 'All done!\n'`，**直接抛出异常 `raise Submitted(...)`**，异常里面带着一条准备好的消息：`{"role": "exit", "content": "All done!\n", "extra": {"exit_status": "Submitted", "submission": "All done!\n"}}`。
3. **异常接管收尾**：
   - 因为半路抛出了 `Submitted` 异常，`execute_actions()` 后半截“把结果包装成 `role="user"`”**根本没机会执行**；
   - 外层 `run()` 里的 `except InterruptAgentFlow as e:`（`Submitted` 正是 `InterruptAgentFlow` 的子类）接住这个异常，把异常里带着的消息加进 `self.messages`——这就是 **`[5] role="exit"`**！
   - 紧接着循环末尾判断 `self.messages[-1].get("role") == "exit"` 成立，`break` 跳出 `while True`，`agent.run()` 把 `[5]` 的 `extra`（`{'exit_status': 'Submitted', 'submission': 'All done!\n'}`）返回给你。

---

## 五、回看官方控制流文档，把代码骨架印在脑子里

现在再打开官方文档 [`docs/advanced/control_flow.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/advanced/control_flow.md)，把它的核心逻辑浓缩成下面这 15 行（先略去第 2 课才讲的超时、格式纠错等护栏代码）：

```python
# 这是 DefaultAgent 最本质的骨架（对应 src/minisweagent/agents/default.py）
while True:
    try:
        # step() 就是这两步：
        message = self.query()          # 1. 问模型，追加 assistant 消息
        self.execute_actions(message)   # 2. 跑命令，追加观察结果（如果交卷会在这抛 Submitted）
    except InterruptAgentFlow as e:     # 无论哪一层喊停（交卷 / 超限 / 中断），统一接住！
        self.add_messages(*e.messages)  # 把异常里带的消息（通常是 role="exit"）写进记录本
    if self.messages[-1].get("role") == "exit":
        break
```

> **为什么要靠“抛异常”来控制停下来，而不是写一堆 `if/else`？**
> 因为喊停的逻辑可能藏在很深的地方（比如 `LocalEnvironment._check_finished()` 里）。如果不用异常，那 `execute()`、`execute_actions()`、`step()` 每一层都要返回状态标志问“结束了吗？”，代码会绕成一团；而用异常（`InterruptAgentFlow` 家族，见 [`exceptions.py`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/src/minisweagent/exceptions.py#L1-L26)），**谁想停或报错，直接把“原因消息”塞进异常里往外抛，最外层 `while True` 统一 `add_messages` 收尾**——这就是官网教程想传达的最核心设计。

---

## 六、亲手验证一个小变化（只改一行，看懂就真懂了）

刚才说过交卷要同时满足“输出暗号”和“`returncode == 0`”。如果模型**虽然输出了暗号，但命令本身执行失败了（`returncode == 1`）**，循环还会停吗？

把第 2 步命令改成 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && false`（`&& false` 会让退出码变成 `1`），再加第 3 步兜底交卷，跑一遍看看：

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

你会看到 `[5]` 没有变成 `exit`，而是记下了 `<returncode>1</returncode>`，循环继续走到第 3 步 `[6]`、`[7]` 才正式结束：

```text
[4] role=assistant | content='尝试交卷但命令失败'
[5] role=user      | content='<returncode>1</returncode>\n<output>\nCOMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\n</output>'
[6] role=assistant | content='重新交卷'
[7] role=exit      | content='Recovered!\n'
```

---

## 七、用自己的话自检 2 个小问题（答对就进第 2 课）

1. 如果你在浏览器或终端里看到 `messages` 的最后一条是 `role="user"`，循环会在下一轮继续做什么？只有最后一条变成什么 `role`，`while True` 才会 `break`？
2. 为什么我们在第 1 课打印的消息里有 `extra={'actions': ..., 'returncode': ...}`，而大模型真正收到请求时却只看 `role` 和 `content`？

> **下节预告（第 2 课）**：把假模型换成真实大模型调用链——读 [`docs/models/local_models.md`](/Users/comet/WorkSpace/Project/Python/mini-swe-agent/docs/models/local_models.md) 和 `litellm_model.py`，弄清为什么原生 `tool_calls` 模式下观察消息会变成 `role="tool"`，以及你之前遇到的 `cost_tracking: ignore_errors` 和 `returncode: -1` 到底怎么来的。
