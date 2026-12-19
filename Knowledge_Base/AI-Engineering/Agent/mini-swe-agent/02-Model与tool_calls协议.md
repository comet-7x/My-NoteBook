---
title: 02 · Model 与 tool_calls 协议
date: 2026-12-17
tags: [AI, Agent, mini-swe-agent, 第2课, tool_calls, litellm]
aliases: []
---

# 第 2 课：Model 与 `tool_calls` 协议

> 参考资料：`docs/models/quickstart.md` · `docs/models/local_models.md` · `docs/models/troubleshooting.md` · `docs/advanced/v2_migration.md`
> 对应源码：`src/minisweagent/models/litellm_model.py` · `src/minisweagent/models/utils/actions_toolcall.py` · `src/minisweagent/agents/default.py`

---

## 1. 从第 1 课留下的 3 个真实协议问题

第 1 课我们用一个最小 `while True` 循环跑通了 `messages → tool_calls → subprocess → role="tool" → Submitted`。但把 Agent 真正接到不同大模型上时，Model 层还要解决 3 个常见坑：

1. **格式出错怎么办**：模型偶尔不按工具调用格式回复（比如只回了一段普通文字、JSON 参数写残了、或者编了一个不存在的工具名）。此时不但要给模型发纠错提示、限制连续出错次数，还得把这一次“已经发出去了的请求”也算进总花费里。
2. **自建/本地模型为什么老报计费错误**：接入 Ollama、vLLM 或自定义视觉模型（如 `vlm.yaml`）时，常会遇到 `This model isn't mapped yet` 报错，必须加上 `cost_tracking: ignore_errors`（或自定义价格表）才能继续。
3. **`returncode: -1` 和 `action was not executed` 从哪来**：有时模型会在同一轮返回多个 `tool_calls`，如果第 1 条命令执行时就触发了结束或异常中断，后面几条没来得及跑的命令该如何向大模型交差？

这一课我们把 Model 层拆成 3 个独立小零件逐个跑通，再把它们组装成一个带计费、纠错和熔断的完整脚本，最后对照 `mini-swe-agent` 真实源码看清每一行的位置。

---

## 2. 确认你的真实模型配置（云端与本地）

`mini-swe-agent` 通过 `litellm`（统一封装上百家大模型接口的 Python 库）发起请求。如果你在第 1 课已经配好了当前终端的环境变量，或者之前跑过 `mini-extra config setup`（全局 `.env`），直接跳过本节即可。

若还没配，按你使用的模型二选一在终端执行：

### 情况 A：云端模型（OpenAI / DeepSeek 等）

```bash
# 示例 1：OpenAI 或兼容接口
export MSWEA_MODEL_NAME="openai/gpt-5.4-mini"
export OPENAI_API_KEY="你的密钥"

# 示例 2：DeepSeek
export MSWEA_MODEL_NAME="deepseek/deepseek-chat"
export DEEPSEEK_API_KEY="你的密钥"
```

### 情况 B：本地模型（Ollama / vLLM / LM Studio 等，参考 `docs/models/local_models.md`）

本地模型**必须带服务商前缀**，并通常需要指定本地地址与关闭价格表报错：

```bash
# 示例 1：Ollama（确保本机已启动 Ollama 并拉取支持工具调用的模型）
export MSWEA_MODEL_NAME="ollama_chat/qwen3:8b"
export OLLAMA_API_BASE="http://localhost:11434"
export MSWEA_COST_TRACKING="ignore_errors"

# 示例 2：vLLM（默认端口 8000，无需 OPENAI_API_KEY）
export MSWEA_MODEL_NAME="hosted_vllm/你的模型名"
export HOSTED_VLLM_API_BASE="http://localhost:8000/v1"
export MSWEA_COST_TRACKING="ignore_errors"

# 示例 3：LM Studio / llama.cpp 等兼容 OpenAI 接口的本地服务
export MSWEA_MODEL_NAME="openai/你的模型名"
export OPENAI_API_BASE="http://localhost:1234/v1"
export OPENAI_API_KEY="local"
export MSWEA_COST_TRACKING="ignore_errors"
```

> **变量说明**：
> - **`export 变量名="值"`**：在当前终端会话里设置环境变量，后续所有命令都能读取。
> - **`MSWEA_COST_TRACKING="ignore_errors"`**：`LitellmModel` 默认会去 LiteLLM 内置价格表查单价；本地或自建模型不在表里时会直接抛出 `RuntimeError`，设为 `"ignore_errors"` 可跳过报错并将费用记为 `0.0`。

---

## 3. 先造出 3 个核心零件

> 下面的命令统一使用 `python`。如果你用 `uv` 或虚拟环境管理依赖，把 `python` 换成 `uv run python` 或你的解释器路径即可。`MSWEA_SILENT_STARTUP=1` 是只对当前命令生效的环境变量，用来屏蔽导入 `mini-swe-agent` 时的启动横幅；`python - <<'PY' ... PY` 是终端多行输入写法，不用新建文件就能直接执行 Python。

### 零件 1：清洗消息、发送 `BASH_TOOL` 并解析 `tool_calls`（含 `FormatError`）

向模型发请求前，Model 层要做两件事：
1. **去掉框架内部字段 `extra`**：`mini-swe-agent` 会在消息字典里塞入 `extra`（记录耗时、花费、原始返回等），但大模型 API 只认识 `role`、`content`、`tool_calls`、`tool_call_id` 这些标准字段，发请求前必须把 `extra` 剥掉。
2. **解析并校验 `tool_calls`**：拿到模型返回的 `tool_calls` 后，逐条检查 4 件事——① 列表是否为空、② `function.arguments` 是否为合法 JSON、③ `function.name` 是否等于 `"bash"`、④ 解析出的字典里有没有 `"command"`。任何一条不满足，就抛出 `FormatError`（把纠错提示包装成 `role="user"` 消息）。

先运行下面这段代码，向你的真实模型发一次请求，并顺便测试空 `tool_calls` 触发 `FormatError` 的效果：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
import json
import os
import litellm
import minisweagent  # 加载全局 .env（若有）
from minisweagent.exceptions import FormatError

BASH_TOOL = {
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Execute a bash command",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string", "description": "The bash command to execute"}},
            "required": ["command"],
        },
    },
}

def prepare_messages(messages: list[dict]) -> list[dict]:
    # 剥掉框架内部使用的 extra 字段，只把标准字段发给模型接口
    return [{k: v for k, v in msg.items() if k != "extra"} for msg in messages]

def parse_tool_calls(tool_calls: list) -> list[dict]:
    if not tool_calls:
        raise FormatError({
            "role": "user",
            "content": "No tool calls found in the response. Every response MUST include at least one tool call.",
            "extra": {"interrupt_type": "FormatError"},
        })
    actions = []
    for tc in tool_calls:
        error_msg = ""
        args = {}
        try:
            args = json.loads(tc.function.arguments)
        except Exception as e:
            error_msg = f"Error parsing tool call arguments: {e}."
        if tc.function.name != "bash":
            error_msg += f"Unknown tool '{tc.function.name}'."
        if not isinstance(args, dict) or "command" not in args:
            error_msg += "Missing 'command' argument in bash tool call."
        if error_msg:
            raise FormatError({
                "role": "user",
                "content": error_msg.strip(),
                "extra": {"interrupt_type": "FormatError"},
            })
        actions.append({"command": args["command"], "tool_call_id": tc.id})
    return actions

model_name = os.getenv("MSWEA_MODEL_NAME", "openai/gpt-5.4-mini")
model_kwargs = {}
if model_name.startswith("hosted_vllm/") and os.getenv("HOSTED_VLLM_API_BASE"):
    model_kwargs["api_base"] = os.getenv("HOSTED_VLLM_API_BASE")
elif model_name.startswith("ollama") and os.getenv("OLLAMA_API_BASE"):
    model_kwargs["api_base"] = os.getenv("OLLAMA_API_BASE")

raw_messages = [
    {"role": "system", "content": "You are a helpful coding assistant. Use the bash tool.", "extra": {"note": "internal"}},
    {"role": "user", "content": "Run pwd to check the current directory."},
]

resp = litellm.completion(
    model=model_name,
    messages=prepare_messages(raw_messages),
    tools=[BASH_TOOL],
    **model_kwargs,
)
actions = parse_tool_calls(resp.choices[0].message.tool_calls or [])
print("真实模型解析出的动作:", actions)

# 再验证空 tool_calls 时会抛出 FormatError
try:
    parse_tool_calls([])
except FormatError as e:
    print("空回复触发 FormatError:", e.messages[0])
PY
```

#### 代码说明

- **`{k: v for k, v in msg.items() if k != "extra"}`**：Python 字典推导式，遍历消息里的每个键值对，把键名是 `"extra"` 的过滤掉，生成一个干净的新字典。
- **`json.loads(tc.function.arguments)`**：大模型返回的 `arguments` 是一段 JSON 字符串（例如 `'{"command": "pwd"}'`），`json.loads(...)` 把它解析成真正的 Python 字典，才能用 `args["command"]` 取值。
- **`try ... except FormatError as e:`**：`try` 块里运行可能报错的代码，`except` 块负责接住指定类型的异常，避免整个脚本直接崩溃退出。

#### 动手填空：补全零件 1 核心代码

试着补全下面 3 处 `TODO`（把 `...` 替换成正确代码）：

```python
def prepare_messages(messages: list[dict]) -> list[dict]:
    return [{k: v for k, v in msg.items() if k != ...} for msg in messages]  # TODO 1: 过滤掉框架内部附加的键名

def parse_tool_calls(tool_calls: list) -> list[dict]:
    if not tool_calls:
        raise FormatError({"role": "user", "content": "No tool calls found.", "extra": {"interrupt_type": "FormatError"}})
    actions = []
    for tc in tool_calls:
        args = ...(tc.function.arguments)  # TODO 2: 把 JSON 字符串解析成字典
        if tc.function.name != ...:        # TODO 3: 校验工具名必须为唯一允许的 bash 工具
            raise FormatError({"role": "user", "content": f"Unknown tool '{tc.function.name}'."})
        actions.append({"command": args["command"], "tool_call_id": tc.id})
    return actions
```

> [!note]- 参考答案（点击展开）
> ```python
> def prepare_messages(messages: list[dict]) -> list[dict]:
>     return [{k: v for k, v in msg.items() if k != "extra"} for msg in messages]
> 
> def parse_tool_calls(tool_calls: list) -> list[dict]:
>     if not tool_calls:
>         raise FormatError({"role": "user", "content": "No tool calls found.", "extra": {"interrupt_type": "FormatError"}})
>     actions = []
>     for tc in tool_calls:
>         args = json.loads(tc.function.arguments)
>         if tc.function.name != "bash":
>             raise FormatError({"role": "user", "content": f"Unknown tool '{tc.function.name}'."})
>         actions.append({"command": args["command"], "tool_call_id": tc.id})
>     return actions
> ```

---

### 零件 2：计费函数与 `cost_tracking="ignore_errors"`

每次拿到模型返回后，框架都会调用 `litellm.cost_calculator.completion_cost(response, model=model_name)` 去内置价格表里查单价并算出本次花费（美元）。

如果接的是自建模型（如 `openai/my-custom-vlm`）或本地模型，价格表里找不到这个名字，默认模式就会直接抛 `RuntimeError`。加上 `cost_tracking="ignore_errors"` 后，查不到价格时不再报错，而是把这笔费用记为 `0.0`。

运行下面代码，对比你的真实模型响应、以及一个未注册的自定义模型在两种模式下的表现：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
from types import SimpleNamespace
import litellm

def calc_cost(response, model_name: str, cost_tracking: str = "default") -> dict[str, float]:
    try:
        cost = litellm.cost_calculator.completion_cost(response, model=model_name)
        if cost <= 0.0:
            raise ValueError(f"Cost must be > 0.0, got {cost}")
    except Exception as e:
        cost = 0.0
        if cost_tracking != "ignore_errors":
            raise RuntimeError(f"Error calculating cost for model {model_name}: {e}") from e
    return {"cost": cost}

# 用 Python 标准库 SimpleNamespace 临时造一个带 .model 和 .usage 属性的对象，模拟未映射的自定义模型返回
fake_custom_resp = SimpleNamespace(model="openai/my-custom-vlm", usage=None)

try:
    calc_cost(fake_custom_resp, "openai/my-custom-vlm", cost_tracking="default")
except RuntimeError as e:
    print("默认模式报错:", str(e).splitlines()[0])

print("ignore_errors 模式返回:", calc_cost(fake_custom_resp, "openai/my-custom-vlm", cost_tracking="ignore_errors"))
PY
```

运行后输出：

```text
默认模式报错: Error calculating cost for model openai/my-custom-vlm: This model isn't mapped yet. model=openai/my-custom-vlm, custom_llm_provider=openai...
ignore_errors 模式返回: {'cost': 0.0}
```

#### 代码说明

- **`types.SimpleNamespace(...)`**：Python 标准库提供的轻量对象构造器，不用专门写 `class`，就能直接创建一个带 `.model`、`.usage` 属性的对象，方便测试函数逻辑。
- **`str(e).splitlines()[0]`**：把异常信息按换行切分后只取第一行，避免整段提示刷屏。

> **如果自建模型需要统计真实花费怎么办？**
> 按官方 `docs/models/local_models.md` 说明，不用 `ignore_errors`，而是写一份 LiteLLM 格式的价格表 JSON，通过参数 `litellm_model_registry` 或环境变量 `LITELLM_MODEL_REGISTRY_PATH` 传给 `LitellmModel` 即可。注意模型名区分大小写，且 `litellm_provider` 必须和前缀或 `custom_llm_provider` 一致。

#### 动手填空：补全零件 2 核心代码

试着补全下面 3 处 `TODO`：

```python
def calc_cost(response, model_name: str, cost_tracking: str = "default") -> dict[str, float]:
    try:
        cost = ...(response, model=model_name)  # TODO 1: 调用 LiteLLM 的计费函数计算本次花费
        if cost <= 0.0:
            raise ValueError(f"Cost must be > 0.0, got {cost}")
    except Exception as e:
        cost = ...                              # TODO 2: 计费失败时的兜底花费值（浮点数）
        if cost_tracking != ...:                # TODO 3: 判断是否未开启“忽略计费错误”模式
            raise RuntimeError(f"Error calculating cost for model {model_name}: {e}") from e
    return {"cost": cost}
```

> [!note]- 参考答案（点击展开）
> ```python
> def calc_cost(response, model_name: str, cost_tracking: str = "default") -> dict[str, float]:
>     try:
>         cost = litellm.cost_calculator.completion_cost(response, model=model_name)
>         if cost <= 0.0:
>             raise ValueError(f"Cost must be > 0.0, got {cost}")
>     except Exception as e:
>         cost = 0.0
>         if cost_tracking != "ignore_errors":
>             raise RuntimeError(f"Error calculating cost for model {model_name}: {e}") from e
>     return {"cost": cost}
> ```

---

### 零件 3：为什么轨迹里会出现 `returncode: -1` 与 `action was not executed`

有些模型一次回复会同时返回 2 条以上的 `tool_calls`（例如 `call_1` 和 `call_2`）。如果第 1 条命令就提前触发了中断（或还没执行完），`outputs` 列表的长度（`1`）就会小于 `actions` 的长度（`2`）。

但大模型 API 规定：**`assistant` 消息里有多少个 `tool_calls`，后面就必须跟着多少条一一对应的 `role="tool"` 消息**（少一个 `tool_call_id` 就会报错）。因此框架会把没来得及执行的动作统一补成一个占位结果：

```python
{"output": "", "returncode": -1, "exception_info": "action was not executed"}
```

运行下面代码，亲眼看看 2 个 `actions` 配 1 个 `outputs` 时是如何补齐的：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
def format_observations(actions: list[dict], outputs: list[dict]) -> list[dict]:
    not_executed = {"output": "", "returncode": -1, "exception_info": "action was not executed"}
    # 用 list 乘法把缺掉的槽位补齐到和 actions 一样长
    padded_outputs = outputs + [not_executed] * (len(actions) - len(outputs))
    results = []
    for action, output in zip(actions, padded_outputs):
        header = f"<exception>{output['exception_info']}</exception>\n" if output.get("exception_info") else ""
        content = f"{header}<returncode>{output['returncode']}</returncode>\n<output>\n{output['output']}</output>"
        results.append({
            "role": "tool",
            "tool_call_id": action["tool_call_id"],
            "content": content,
            "extra": {"returncode": output["returncode"], "exception_info": output.get("exception_info")},
        })
    return results

actions = [{"command": "echo hi", "tool_call_id": "call_1"}, {"command": "ls", "tool_call_id": "call_2"}]
outputs = [{"output": "hi\n", "returncode": 0, "exception_info": ""}]

for msg in format_observations(actions, outputs):
    print(f"role={msg['role']} | id={msg['tool_call_id']} | rc={msg['extra']['returncode']} | content={msg['content']!r}")
PY
```

输出：

```text
role=tool | id=call_1 | rc=0 | content='<returncode>0</returncode>\n<output>\nhi\n</output>'
role=tool | id=call_2 | rc=-1 | content='<exception>action was not executed</exception>\n<returncode>-1</returncode>\n<output>\n</output>'
```

所以看到 `returncode: -1` 和 `action was not executed` 时，**并不一定是命令运行崩溃了**——它往往只是“同一轮前面的命令已经提前中断了，这条后续命令压根没执行，框架用 `-1` 帮你把 `tool_call_id` 对齐”。

#### 动手填空：补全零件 3 核心代码

试着补全下面 3 处 `TODO`：

```python
def format_observations(actions: list[dict], outputs: list[dict]) -> list[dict]:
    not_executed = {"output": "", "returncode": ..., "exception_info": "action was not executed"}  # TODO 1: 未执行动作的占位退出码
    padded_outputs = outputs + [not_executed] * (...)  # TODO 2: 计算 outputs 比 actions 少了几项
    results = []
    for action, output in ...(actions, padded_outputs):  # TODO 3: 用内置函数把两个列表按位置一一配对
        results.append({"role": "tool", "tool_call_id": action["tool_call_id"], "content": str(output)})
    return results
```

> [!note]- 参考答案（点击展开）
> ```python
> def format_observations(actions: list[dict], outputs: list[dict]) -> list[dict]:
>     not_executed = {"output": "", "returncode": -1, "exception_info": "action was not executed"}
>     padded_outputs = outputs + [not_executed] * (len(actions) - len(outputs))
>     results = []
>     for action, output in zip(actions, padded_outputs):
>         results.append({"role": "tool", "tool_call_id": action["tool_call_id"], "content": str(output)})
>     return results
> ```

---

## 4. 把 3 个零件组装起来，跑通带计费与纠偏的完整循环

现在把前面 3 个零件拼进一个完整的 `query_model` + `while True` 循环里，并加入真实框架里的两条关键规则：
1. **先算钱，再解析**：`query_model()` 拿到接口返回后，先调 `calc_cost()` 算出本次费用；哪怕后面 `parse_tool_calls()` 抛出 `FormatError`，也会把 `cost` 塞进 `e.messages[0]["extra"]` 再往上抛。
2. **补记花费 + 连续出错熔断**：外层 `except FormatError as e:` 接住异常后，先把 `cost` 累加到总账 `total_cost`，再让连续出错次数 `n_consecutive_format_errors += 1`；一旦连续达到 `3` 次（`max_consecutive_format_errors = 3`），直接追加 `role="exit"`（`RepeatedFormatError`）跳出循环；只要中间正常走通一轮，计数就清零。

在终端运行下面这段组装好的脚本（它会先向你的真实模型发 1 次任务请求，再用 `assert` 自检循环结果与 `FormatError` 计费/熔断分支）：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
import json
import os
import subprocess
import litellm
import minisweagent
from minisweagent.exceptions import FormatError, InterruptAgentFlow, Submitted

BASH_TOOL = {
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Execute a bash command",
        "parameters": {
            "type": "object",
            "properties": {"command": {"type": "string", "description": "The bash command to execute"}},
            "required": ["command"],
        },
    },
}

def prepare_messages(messages: list[dict]) -> list[dict]:
    return [{k: v for k, v in msg.items() if k != "extra"} for msg in messages]

def calc_cost(response, model_name: str, cost_tracking: str) -> dict[str, float]:
    try:
        cost = litellm.cost_calculator.completion_cost(response, model=model_name)
        if cost <= 0.0:
            raise ValueError(f"Cost must be > 0.0, got {cost}")
    except Exception as e:
        cost = 0.0
        if cost_tracking != "ignore_errors":
            raise RuntimeError(f"Cost error: {e}") from e
    return {"cost": cost}

def parse_tool_calls(tool_calls: list) -> list[dict]:
    if not tool_calls:
        raise FormatError({
            "role": "user",
            "content": "No tool calls found in the response. Every response MUST include at least one tool call.",
            "extra": {"interrupt_type": "FormatError"},
        })
    actions = []
    for tc in tool_calls:
        error_msg, args = "", {}
        try:
            args = json.loads(tc.function.arguments)
        except Exception as e:
            error_msg = f"Error parsing tool call arguments: {e}."
        if tc.function.name != "bash":
            error_msg += f"Unknown tool '{tc.function.name}'."
        if not isinstance(args, dict) or "command" not in args:
            error_msg += "Missing 'command' argument in bash tool call."
        if error_msg:
            raise FormatError({"role": "user", "content": error_msg.strip(), "extra": {"interrupt_type": "FormatError"}})
        actions.append({"command": args["command"], "tool_call_id": tc.id})
    return actions

def query_model(messages: list[dict], model_name: str, model_kwargs: dict, cost_tracking: str) -> dict:
    resp = litellm.completion(model=model_name, messages=prepare_messages(messages), tools=[BASH_TOOL], **model_kwargs)
    cost_output = calc_cost(resp, model_name, cost_tracking)  # 1. 先算钱
    try:
        actions = parse_tool_calls(resp.choices[0].message.tool_calls or [])  # 2. 再解析
    except FormatError as e:
        e.messages[0]["extra"].update(cost_output)  # 3. 哪怕格式错也要带上本次费用
        raise
    msg = resp.choices[0].message.model_dump()
    msg["extra"] = {"actions": actions, **cost_output}
    return msg

def execute_command(command: str) -> dict:
    res = subprocess.run(command, shell=True, text=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    output = res.stdout or ""
    lines = output.lstrip().splitlines(keepends=True)
    if lines and lines[0].strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT" and res.returncode == 0:
        raise Submitted({"role": "exit", "content": "".join(lines[1:]), "extra": {"exit_status": "Submitted"}})
    return {"output": output, "returncode": res.returncode, "exception_info": ""}

def format_observations(actions: list[dict], outputs: list[dict]) -> list[dict]:
    not_executed = {"output": "", "returncode": -1, "exception_info": "action was not executed"}
    padded = outputs + [not_executed] * (len(actions) - len(outputs))
    return [
        {
            "role": "tool",
            "tool_call_id": a["tool_call_id"],
            "content": f"<returncode>{o['returncode']}</returncode>\n<output>\n{o['output']}</output>",
            "extra": {"returncode": o["returncode"]},
        }
        for a, o in zip(actions, padded)
    ]

model_name = os.getenv("MSWEA_MODEL_NAME", "openai/gpt-5.4-mini")
cost_tracking = os.getenv("MSWEA_COST_TRACKING", "default")
model_kwargs = {}
if model_name.startswith("hosted_vllm/") and os.getenv("HOSTED_VLLM_API_BASE"):
    model_kwargs["api_base"] = os.getenv("HOSTED_VLLM_API_BASE")
elif model_name.startswith("ollama") and os.getenv("OLLAMA_API_BASE"):
    model_kwargs["api_base"] = os.getenv("OLLAMA_API_BASE")

messages = [
    {"role": "system", "content": "You have a bash tool. Submit by running: echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && echo <summary>."},
    {"role": "user", "content": "Run pwd, then submit."},
]
total_cost = 0.0
n_consecutive_format_errors = 0
max_consecutive_format_errors = 3

while True:
    try:
        assistant_msg = query_model(messages, model_name, model_kwargs, cost_tracking)
        total_cost += assistant_msg["extra"]["cost"]
        messages.append(assistant_msg)
        outputs = [execute_command(a["command"]) for a in assistant_msg["extra"]["actions"]]
        messages.extend(format_observations(assistant_msg["extra"]["actions"], outputs))
        n_consecutive_format_errors = 0  # 正常走通一轮就清零
    except FormatError as e:
        total_cost += e.messages[0].get("extra", {}).get("cost", 0.0)  # 补记费用
        n_consecutive_format_errors += 1
        if n_consecutive_format_errors >= max_consecutive_format_errors:
            messages.extend(e.messages)
            messages.append({"role": "exit", "content": "RepeatedFormatError", "extra": {"exit_status": "RepeatedFormatError"}})
        else:
            messages.extend(e.messages)
    except InterruptAgentFlow as e:
        messages.extend(e.messages)
    if messages[-1].get("role") == "exit":
        break

assert messages[-1]["role"] == "exit"
print("退出状态:", messages[-1]["extra"]["exit_status"], "| 总轮数消息数:", len(messages), "| 总花费:", round(total_cost, 6))
PY
```

#### 动手填空：补全第 4 节主循环核心代码

试着补全下面 3 处 `TODO`：

```python
try:
    actions = parse_tool_calls(resp.choices[0].message.tool_calls or [])
except FormatError as e:
    ...  # TODO 1: 把 cost_output 合并进 e.messages[0]["extra"]，确保格式出错也记账
    raise

# ... 主循环中 ...
try:
    step()
    n_consecutive_format_errors = ...  # TODO 2: 只要有一轮正常走通，就重置连续出错计数
except FormatError as e:
    total_cost += e.messages[0].get("extra", {}).get("cost", 0.0)
    n_consecutive_format_errors += 1
    if n_consecutive_format_errors >= max_consecutive_format_errors:
        messages.append({"role": "exit", "content": ..., "extra": {"exit_status": ...}})  # TODO 3: 填入连续格式超限的退出状态名
```

> [!note]- 参考答案（点击展开）
> ```python
> try:
>     actions = parse_tool_calls(resp.choices[0].message.tool_calls or [])
> except FormatError as e:
>     e.messages[0]["extra"].update(cost_output)
>     raise
> 
> # ... 主循环中 ...
> try:
>     step()
>     n_consecutive_format_errors = 0
> except FormatError as e:
>     total_cost += e.messages[0].get("extra", {}).get("cost", 0.0)
>     n_consecutive_format_errors += 1
>     if n_consecutive_format_errors >= max_consecutive_format_errors:
>         messages.append({"role": "exit", "content": "RepeatedFormatError", "extra": {"exit_status": "RepeatedFormatError"}})
> ```

---

## 5. 对照 `mini-swe-agent` 真实源码

你刚刚手写的 3 个零件和主循环，在真实仓库里分别对应以下文件与函数：

| 你手写的零件 | 仓库真实源码位置 | 真实源码做了哪些扩展 |
| :--- | :--- | :--- |
| `prepare_messages` | `src/minisweagent/models/litellm_model.py` (`_prepare_messages_for_api`, 76-79 行) | 除了剥掉 `extra`，还处理 Anthropic thinking 块排序与 `set_cache_control` 缓存标记 |
| `calc_cost` | `src/minisweagent/models/litellm_model.py` (`_calculate_cost`, 108-126 行) | 报错时记录 `logger.critical` 并附上 `MSWEA_COST_TRACKING` 与文档链接 |
| `parse_tool_calls` | `src/minisweagent/models/utils/actions_toolcall.py` (`parse_toolcall_actions`, 30-76 行) | 用 Jinja2 渲染 `format_error_template`，并传入 `finish_reason` 判断是否因 `max_tokens` 截断 |
| `format_observations` | `src/minisweagent/models/utils/actions_toolcall.py` (`format_toolcall_observation_messages`, 79-113 行) | 同样用 `not_executed = {"output": "", "returncode": -1, "exception_info": "action was not executed"}` 补位，还支持 `multimodal_regex` 提取图片 |
| `query_model` 的先算钱后解析 | `src/minisweagent/models/litellm_model.py` (`query`, 81-106 行) | 增加 `retry(...)` 指数退避重试（遇到 `AuthenticationError` 等 `abort_exceptions` 不重试），并把完整 `response` 写入 `extra` |
| 主循环 `FormatError` 计费与熔断 | `src/minisweagent/agents/default.py` (`run`, 96-115 行) | 默认 `max_consecutive_format_errors = 3`（可在 YAML 里配置），并在 `finally` 里每步保存轨迹 |

> **顺带一提**：仓库里还有两类你可能会在翻目录时看到的文件：
> - `src/minisweagent/models/utils/actions_text.py`：v1 时期的纯文本正则解析 + `role="user"` 观察格式，现仅保留给特定纯文本模型（如 `LitellmTextbasedModelConfig`）或离线测试用。
> - `src/minisweagent/models/test_models.py`（`DeterministicToolcallModel`、`DeterministicModel`）：**仅用于离线单元测试的替身模型**，不发真实网络请求。

下面用真实框架的 `LitellmModel` 直接配置并测试一条真实请求（如果你接的是本地 OpenAI 兼容服务，把 `model_name` 和 `model_kwargs` 换成你的配置即可）：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
import os
from minisweagent.models.litellm_model import LitellmModel

model = LitellmModel(
    model_name=os.getenv("MSWEA_MODEL_NAME", "openai/gpt-5.4-mini"),
    cost_tracking=os.getenv("MSWEA_COST_TRACKING", "default"),
)
msg = model.query([
    {"role": "system", "content": "Use the bash tool."},
    {"role": "user", "content": "Run echo hello_v2"},
])
print("模型返回 actions:", msg["extra"]["actions"])
print("本次花费(美元):", msg["extra"]["cost"])
PY
```

#### 动手填空：用 `LitellmModel` 配置自建/本地 OpenAI 兼容模型

按 `docs/models/local_models.md`，补全下面自建模型配置中的 2 处 `TODO`：

```python
from minisweagent.models.litellm_model import LitellmModel

model = LitellmModel(
    model_name="my-custom-vlm",
    # TODO 1: 补充 model_kwargs 字典，指定 custom_llm_provider="openai"、api_base="https://your-endpoint/v1" 和 api_key="local"
    ...,
    cost_tracking=...,  # TODO 2: 填入忽略未映射模型计费报错的模式名
)
```

> [!note]- 参考答案（点击展开）
> ```python
> from minisweagent.models.litellm_model import LitellmModel
> 
> model = LitellmModel(
>     model_name="my-custom-vlm",
>     model_kwargs={
>         "custom_llm_provider": "openai",
>         "api_base": "https://your-endpoint/v1",
>         "api_key": "local",
>     },
>     cost_tracking="ignore_errors",
> )
> ```

---

## 6. 动手观察与小练习

### 练习 1：为什么 `FormatError` 必须“先算钱、再抛异常”？

- **问题**：对比 `src/minisweagent/models/litellm_model.py`（85-98 行）和 `src/minisweagent/agents/default.py`（100-114 行）：如果把 `self._calculate_cost(response)` 放到 `self._parse_actions(response)` 后面，会发生什么问题？
- **提示**：先看云端按 token 计费的模型和本地免费模型在这里的差异——云端接口只要返回了响应，服务端就已经扣费了；而本地模型 `cost` 通常是 `0.0`，容易让人忽略这个 bug。再想想 `DefaultAgent.query()` 里的 `self.cost += ...` 是在哪一行执行的。

> [!note]- 参考答案（点击展开）
> 1. **云端模型会漏记账并绕过 `cost_limit`**：一旦 `self._parse_actions(response)` 抛出 `FormatError`，`DefaultAgent.query()` 里的 `self.cost += message.get("extra", {}).get("cost", 0.0)` 根本不会被执行到。如果模型反复输出无效格式，真实账单一直在涨，但 `self.cost` 却始终不增加，导致预算熔断失效。
> 2. **所以必须先算钱再解析**：`LitellmModel.query()` 先执行 `self._calculate_cost(response)` 并把费用塞进 `e.messages[0]["extra"]`，再由 `DefaultAgent.run()` 在 `except FormatError as e:` 里把这笔费用补加到 `self.cost`。

### 练习 2：`returncode: -1` 和 `action was not executed` 一定是命令执行失败了吗？

- **问题**：在 `.traj.json` 轨迹里看到一条 `role="tool"` 消息写着 `<exception>action was not executed</exception>` 和 `<returncode>-1</returncode>`，这说明那条 bash 命令运行报错了吗？它真实发生了什么？
- **提示**：回头看 `src/minisweagent/models/utils/actions_toolcall.py` 的 88-90 行 `padded_outputs = outputs + [not_executed] * (len(actions) - len(outputs))`。云端 API 和本地引擎对 `assistant.tool_calls` 数量与后续 `role="tool"` 数量有什么要求？

> [!note]- 参考答案（点击展开）
> 1. **不是命令运行失败，而是“压根没执行”**：当模型在一轮回复里返回了多条 `tool_calls`（比如 2 条），而前面某一条提前中断了（`outputs` 只有 1 条），后面的动作没有机会放进子进程执行。
> 2. **用来对齐 `tool_call_id` 数量**：OpenAI 等云端 API 严格要求每条 `tool_call_id` 都必须有一条对应的 `role="tool"` 回复，否则下一轮请求会直接报 HTTP 400。因此 `format_toolcall_observation_messages()` 用 `returncode: -1` 和 `"action was not executed"` 补齐剩余槽位。

### 练习 3：自建或本地模型写 `cost_tracking: "ignore_errors"` 能解决“接口连不上”吗？

- **问题**：你在 `vlm.yaml` 里配置了 `cost_tracking: "ignore_errors"`，它能解决连接超时或模型名找不到服务商的问题吗？如果遇到 `LLM Provider NOT provided` 或连接失败，该检查哪两个字段？
- **提示**：区分“发请求前/发请求时”（`litellm.completion`）和“收到返回后”（`litellm.cost_calculator.completion_cost`）两个阶段；本地模型如 Ollama（`ollama_chat/...`）、vLLM（`hosted_vllm/...`）和 OpenAI 兼容服务（`openai/...`）需要填对哪两个配置？

> [!note]- 参考答案（点击展开）
> 1. **不能解决连不上或找不到服务商**：`cost_tracking: "ignore_errors"` 只作用于收到响应后的 `_calculate_cost()` 阶段，用来忽略“内置价格表里查不到该模型单价”导致的 `RuntimeError`。
> 2. **发请求阶段的报错要查 `model_name` 前缀和 `model_kwargs`**：
>    - 若报 `LLM Provider NOT provided`，说明 `model_name` 没加服务商前缀（如 `ollama_chat/`、`hosted_vllm/`、`openai/`），或者没在 `model_kwargs` 里写 `custom_llm_provider: "openai"`。
>    - 若连不上服务，检查 `model_kwargs.api_base` 的地址和端口是否正确（例如本地服务是否加了 `/v1`）。
