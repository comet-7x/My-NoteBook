---
title: 01 · 最小 Agent 循环
date: 2026-12-16
tags: [AI, Agent, mini-swe-agent, 第1课, control_flow]
aliases: []
---

# 第 1 课：最小 Agent 循环

> 参考资料：[`minimal-agent.com`](https://minimal-agent.com/#our-first-prototype-in-50-lines) · `docs/advanced/control_flow.md` · `docs/models/quickstart.md` · `docs/models/local_models.md`

## 1. 为什么需要一个循环

大模型本身只能接收文字和工具定义，然后输出文字或“我想调用哪个工具”的请求，不能自己打开你的电脑终端运行命令。

如果不用循环，你每次都得当“人工传话筒”：把问题发给模型 → 模型回复“请运行 `pwd`” → 你自己在终端敲 `pwd`（意思是“打印当前工作目录路径”）→ 把结果复制回去 → 再问下一步。

Coding Agent 做的事，就是在真实大模型外面套一个 `while` 循环（不断重复执行同一套步骤，直到满足退出条件），替模型把“跑命令 + 把结果还给模型”自动化：

1. 把对话记录和可用工具说明书发给真实模型；
2. 模型在回复里发出一个工具调用请求（`tool_calls`，表示它想运行某条终端命令）；
3. 程序在本地的 bash（最常见的命令行解释器，用来接收并执行终端命令）里执行这条命令，拿到输出；
4. 把执行结果放回对话记录，再发给模型；
5. 如果模型没按规矩调用工具或命令失败，把错误信息也放回对话记录，让模型在下一轮自己修正；
6. 重复上面过程，直到模型执行约定好的结束命令。

这一课按“先准备真实模型 → 逐个写出并跑通 3 个小零件 → 再把它们放进 `while` 循环串起来 → 最后对照 `mini-swe-agent` 真实源码”的顺序完成。

---

## 2. 先配好你的真实模型

`mini-swe-agent` 使用 `litellm`（一个统一封装 OpenAI、Anthropic、DeepSeek、本地模型等上百家接口的 Python 库）来调用大模型。

如果你之前已经运行过仓库的初始化命令 `mini-extra config setup`，跳过下面这步即可（`mini-swe-agent` 会自动从你的全局 `.env` 文件读取配置）。否则，按你使用**云端模型**还是**本地模型**，在当前终端运行前二选一配置：

### 情况 A：使用云端模型（OpenAI / DeepSeek 等）

设置模型名和对应服务商的 API Key（调用云端模型服务的密钥）：

```bash
# 示例 1：OpenAI 或兼容接口（若用自定义/中转地址，可再加 OPENAI_API_BASE）
export MSWEA_MODEL_NAME="openai/gpt-5.4-mini"
export OPENAI_API_KEY="你的密钥"

# 示例 2：DeepSeek
export MSWEA_MODEL_NAME="deepseek/deepseek-chat"
export DEEPSEEK_API_KEY="你的密钥"
```

### 情况 B：使用本地模型（Ollama / vLLM / LM Studio 等）

如果你在本机跑本地模型（不用云端 API 密钥，也不用花接口费用），只需注意两点（详见官方 `docs/models/local_models.md`）：
1. 选一个**支持工具调用（Tool Calling）**的本地模型（例如 Qwen3、Qwen2.5-Coder 等），如果模型本身不支持原生 `tool_calls`，后面循环里就会反复触发“未调用工具”的纠偏提示；
2. 模型名必须带服务商前缀，告诉 `litellm` 用哪种本地协议和本地端口地址（`api_base`）通信，并关掉内置价格表查询报错：

```bash
# 示例 1：Ollama（先确保本机已启动 Ollama，并拉取了支持工具调用的模型）
export MSWEA_MODEL_NAME="ollama_chat/qwen3:8b"
export OLLAMA_API_BASE="http://localhost:11434"
export MSWEA_COST_TRACKING="ignore_errors"

# 示例 2：vLLM（参考 docs/models/local_models.md，默认端口 8000）
export MSWEA_MODEL_NAME="hosted_vllm/你的模型名"
export HOSTED_VLLM_API_BASE="http://localhost:8000/v1"
export MSWEA_COST_TRACKING="ignore_errors"

# 示例 3：LM Studio / llama.cpp 等兼容 OpenAI 接口的本地服务（把端口换成你本机实际端口）
export MSWEA_MODEL_NAME="openai/你的模型名"
export OPENAI_API_BASE="http://localhost:1234/v1"
export OPENAI_API_KEY="local"
export MSWEA_COST_TRACKING="ignore_errors"
```

> **命令说明**：
> - **`export 变量名="值"`**：在当前终端窗口里设置环境变量，设置后接下来运行的每条命令都能读到它（不同于写在单条命令最前面、只生效一次的临时变量）。
> - **`MSWEA_MODEL_NAME`**：`mini-swe-agent` 约定的默认模型环境变量，格式通常是 `服务商前缀/模型名`（详见 `docs/models/quickstart.md`）。比如 `ollama_chat/` 走 Ollama 对话接口，`hosted_vllm/` 走 vLLM 接口（且无需填 `OPENAI_API_KEY`），`openai/` 走 OpenAI 兼容接口。**不要省略前缀**直接写裸模型名（如 `Qwen4-35B-A3B`），否则 `litellm` 会直接报错 `LLM Provider NOT provided`。
> - **`OLLAMA_API_BASE` / `HOSTED_VLLM_API_BASE` / `OPENAI_API_BASE`**：本地或内网推理服务的访问地址（如 `http://localhost:端口` 或 `http://<服务地址>:端口/v1`），后面的脚本会把它传给 `litellm` 的 `api_base` 参数，覆盖默认的云端官方网址。
> - **`OPENAI_API_KEY="local"`**：只要前缀用了 `openai/`，客户端库就会校验密钥不能为空（不设置会报 `Missing credentials`）；本地服务通常不校验真实密钥，填任意非空占位字符串即可。若 vLLM 用 `hosted_vllm/` 前缀则无需设置它。
> - **`MSWEA_COST_TRACKING="ignore_errors"`**：`mini-swe-agent` 的 `LitellmModel` 默认会按内置价格表计算每次调用花费；本地模型或自定义模型通常不在内置价格表里，查不到单价时会报错。设为 `"ignore_errors"` 可先跳过计费报错（也可以按 `docs/models/local_models.md` 配一份自定义价格表 JSON）。

---

## 3. 先造出 3 个真实零件

### 零件 1：用 `BASH_TOOL` 向真实模型发一次请求

在 `mini-swe-agent` v2 中，传给大模型的对话记录是一个 Python 列表（`list`，按顺序存放多项数据），叫 `messages`。里面每条消息是一个字典（`dict`，由“键: 值”组成），常见的 5 种角色（`role`）如下：

- `"system"`：开头给模型的规则说明；
- `"user"`：用户输入的任务（以及模型格式出错时发回去的纠错提醒）；
- `"assistant"`：模型返回的回复（除了文字 `content`，还会带一个 `tool_calls` 列表，记录它要调的工具和参数）；
- `"tool"`：程序把终端命令的执行结果还给模型时用的角色；
- `"exit"`：`mini-swe-agent` 内部用来标记任务结束的消息（只留给框架自己用，不会发给大模型）。

为了让真实模型知道它可以操作终端，请求接口时还要附带一份工具说明书 `BASH_TOOL`（采用 JSON Schema 格式告诉模型：你有一个叫 `bash` 的工具，参数是字符串 `command`）。

先在终端运行下面这段代码，单独测试“带着 `BASH_TOOL` 向真实模型问一次”（若使用 `uv` 或虚拟环境，把 `python` 换成 `uv run python` 或你的解释器路径即可）：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
import os
import litellm
import minisweagent  # 导入时会自动加载 mini-extra config setup 保存的全局 .env

BASH_TOOL = {
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Execute a bash command",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "The bash command to execute"}
            },
            "required": ["command"],
        },
    },
}

model_name = os.getenv("MSWEA_MODEL_NAME")
assert model_name, "请先通过 export MSWEA_MODEL_NAME=... 或 mini-extra config setup 配置模型名"
api_base = os.getenv("OPENAI_API_BASE") or os.getenv("HOSTED_VLLM_API_BASE") or os.getenv("OLLAMA_API_BASE")
model_kwargs = {"api_base": api_base} if api_base else {}

messages = [
    {"role": "system", "content": "You are a helpful coding assistant. Always use the bash tool."},
    {"role": "user", "content": "Task: 用命令查看当前工作目录"},
]

response = litellm.completion(model=model_name, messages=messages, tools=[BASH_TOOL], **model_kwargs)
msg = response.choices[0].message.model_dump()
print("模型全部信息:", msg)
print("\n---\n\n模型回复角色:", msg["role"])
print("模型文字说明:", msg.get("content"))
print("模型工具调用:", msg.get("tool_calls"))
PY
```

> **这里的新写法说明**：
> - **`MSWEA_SILENT_STARTUP=1`**：写在命令最前面，表示“仅对这一次运行临时设置环境变量”。对照 `src/minisweagent/__init__.py` 和 `src/minisweagent/models/__init__.py`，未设置它时导入 `mini-swe-agent` 会打印版本号、v2 迁移链接、全局配置文件路径，以及（设置限额时的）全局花费/调用上限提示；设为 `1` 可屏蔽这些启动横幅，让输出更干净。
> - **`python - <<'PY'` 到最后的 `PY`**：终端的 Here-Document（多行输入）语法，不用新建 `.py` 文件就能直接运行多行 Python 代码。`-` 让 `python` 从标准输入读代码；`<<'PY'` 把到单独一行 `PY` 为止的内容传入；`'PY'` 加单引号防止终端提前展开 `$` 或反斜杠。
> - **`os.getenv("MSWEA_MODEL_NAME")`**：从环境变量读取模型名；后面的 `assert 条件, "提示"` 是断言检查，如果没读到模型名就立刻报错提醒。
> - **`model_kwargs` 与 `**model_kwargs`**：如果用户设置了本地模型地址（`api_base`），就把 `{"api_base": api_base}` 装进字典；`**model_kwargs` 是 Python 的字典关键字解包写法，相当于把字典里的键值拆开作为命名参数（`api_base="..."`）传给 `litellm.completion`。如果用云端官方接口、没设这些地址变量，`model_kwargs` 就是空字典 `{}`，等于什么都不多传。
> - **`response.choices[0].message.model_dump()`**：大模型接口可能返回多个候选项，`.choices[0]` 取第 1 条消息对象，`.model_dump()` 把它转成普通的 Python 字典，方便查看和存进 `messages`。

运行后，你会看到真实模型返回了 `role: assistant`，以及类似下面的 `tool_calls`：

```text
模型工具调用: [{'id': 'call_...', 'type': 'function', 'function': {'name': 'bash', 'arguments': '{"command": "pwd"}'}}]
```

注意两点真实情况（这也是为什么必须用真模型实验）：
1. **`arguments` 是一段 JSON 字符串**（例如 `'{"command": "pwd"}'`），不是现成的字典，下一步需要用 `json.loads(...)` 解析；
2. **每个工具调用都有一个唯一编号 `id`**（如 `'call_...'`），后面把命令输出还给模型时必须带着一模一样的 `tool_call_id`。

另外，在 `模型全部信息` 里你还会看到几个常见字段，顺手认清它们即可：
- **`tool_calls` 与 `function_call`**：`tool_calls` 是当前标准的工具调用列表（一次可列出多个工具调用）；`function_call` 是早期单函数调用接口遗留的旧字段，传了 `tools` 参数时它通常为 `None`（注意它和 OpenAI Responses API 里 `type: "function_call"` 的结构不是一回事）。
- **`reasoning_content` 与 `reasoning`**：带思考能力的模型可能会把推理过程放在这里。`reasoning_content` 是 `litellm` 统一后的字段名；部分推理后端（如 vLLM）还会额外透传一个兼容字段 `reasoning`，内容通常与 `reasoning_content` 一致。
- **`refusal`**：模型因安全策略等原因拒绝响应时的说明文本；正常返回时为 `None`（或省略不返回），`mini-swe-agent` 主循环里不会用到它。

#### 动手填空：补全零件 1 核心代码

先不看上面代码，试着补全下面 3 个空位（`___`），巩固“带工具说明书发请求并取出消息字典”的写法：

```python
# 假定已按上面定义好 model_name、model_kwargs、BASH_TOOL、messages
response = litellm.completion(
    model=model_name,
    messages=messages,
    tools=___,       # 1. 把 bash 工具说明书传给模型
    **model_kwargs,
)
msg = ___            # 2. 取出第 1 条回复并转成普通 Python 字典
print("模型工具调用:", ___)  # 3. 安全读取其中的 tool_calls 字段
```

<details>
<summary>参考答案（点击展开）</summary>

```python
response = litellm.completion(
    model=model_name,
    messages=messages,
    tools=[BASH_TOOL],
    **model_kwargs,
)
msg = response.choices[0].message.model_dump()
print("模型工具调用:", msg.get("tool_calls"))
```

</details>

---

### 零件 2：解析 `tool_calls` 并执行命令，组装 `role="tool"` 消息

拿到真实模型返回的 `tool_call` 后，第二个零件要做三件事：
1. 用 Python 标准库 `json.loads(...)` 把参数字符串解析成字典，取出 `command`；
2. 用标准库 `subprocess.run(...)` 在本机终端执行这条命令；
3. 把退出码和输出打包成一条 **`role="tool"`** 的字典，填上对应的 `tool_call_id`。

单独运行下面代码，测试解析一个 `tool_call` 并在本机执行 `pwd`：

```bash
python - <<'PY'
import json
import subprocess


def execute_tool_call(tool_call_id: str, arguments_json: str) -> dict:
    args = json.loads(arguments_json)
    command = args["command"]
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    output = result.stdout + result.stderr
    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": f"<returncode>{result.returncode}</returncode>\n<output>\n{output}</output>",
    }


tool_msg = execute_tool_call("call_demo_1", '{"command": "pwd"}')
print(tool_msg)
PY
```

> **这里的新写法说明**：
> - **`import json` 与 `json.loads(arguments_json)`**：`json` 是处理 JSON 文本的标准库，`json.loads` 把字符串 `'{"command": "pwd"}'` 转回 Python 字典 `{"command": "pwd"}`。
> - **`import subprocess` 与 `subprocess.run(...)`**：`subprocess` 是 Python 自带的“子进程”标准库，用来启动终端执行命令。
>   - `shell=True`：把字符串交给系统 shell（如 bash）执行；
>   - `capture_output=True`：拦截输出存进对象，不直接刷屏；
>   - `text=True`：直接返回字符串，而不是原始字节。
> - **`result.stdout + result.stderr`**：`stdout` 是命令的正常输出，`stderr` 是错误输出（比如命令敲错时的报错信息），拼在一起模型才能看见完整现场。
> - **`result.returncode`**：命令退出码（终端约定：`0` 表示执行成功，非 `0` 表示失败）。
> - **`tool_call_id`**：大模型接口硬性要求——如果 `assistant` 消息发起了 `tool_calls`，下一轮请求里每一条调用都必须配一条同 `tool_call_id` 的 `role="tool"` 消息，否则接口会直接报错拒收。

运行后会打印一条包含当前目录和 `returncode=0` 的 `role="tool"` 字典（当前工作目录已用 `/path/to/your/cwd` 占位）：

```text
{'role': 'tool', 'tool_call_id': 'call_demo_1', 'content': '<returncode>0</returncode>\n<output>\n/path/to/your/cwd\n</output>'}
```

#### 动手填空：补全零件 2 核心代码

试着补全下面 4 个空位，把模型传来的 JSON 参数变成一条标准的 `role="tool"` 消息：

```python
import json
import subprocess

def execute_tool_call(tool_call_id: str, arguments_json: str) -> dict:
    args = ___           # 1. 把 JSON 字符串解析成字典
    command = args["command"]
    result = subprocess.run(command, shell=True, ___)  # 2. 捕获输出并返回字符串
    output = result.stdout + result.stderr
    return {
        "role": ___,     # 3. 填工具结果对应的角色名
        ___: tool_call_id,  # 4. 填与模型请求对应的 ID 键名
        "content": f"<returncode>{result.returncode}</returncode>\n<output>\n{output}</output>",
    }
```

<details>
<summary>参考答案（点击展开）</summary>

```python
import json
import subprocess

def execute_tool_call(tool_call_id: str, arguments_json: str) -> dict:
    args = json.loads(arguments_json)
    command = args["command"]
    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    output = result.stdout + result.stderr
    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": f"<returncode>{result.returncode}</returncode>\n<output>\n{output}</output>",
    }
```

</details>

> [!note]+ 参考答案（点击展开）
> ```python
> import json
> import subprocess
>
> def execute_tool_call(tool_call_id: str, arguments_json: str) -> dict:
>     args = json.loads(arguments_json)
>     command = args["command"]
>     result = subprocess.run(command, shell=True, capture_output=True, text=True)
>     output = result.stdout + result.stderr
>     return {
>         "role": "tool",
>         "tool_call_id": tool_call_id,
>         "content": f"<returncode>{result.returncode}</returncode>\n<output>\n{output}</output>",
>     }
> ```


> **延伸笔记：从零件 2 看协议边界与记忆层（Memory）**
> 1. **`tool_call_id` 是哪里来的？做记忆（Memory）时能改吗？**
>    它由**模型服务端或推理引擎**在返回 `tool_calls` 时生成，没有全行业统一格式（不是固定的雪花 ID：OpenAI 常见 `call_...`，Anthropic 常见 `toolu_...`，本地推理引擎也可能是 `chatcmpl-tool-...` 或随机串），只要求同一次对话里唯一且能配对。在**继续发给模型的当前对话上下文**里，不能只替换一边，否则接口会因配对失败报错；如果要做离线存储或长期记忆检索，在自己的数据表里另加内部序号即可，不必改掉原始 `tool_call_id`（除非整段历史已经被压缩成纯文本摘要）。
> 2. **为什么很多 Agent 会自己重构消息结构，而不直接存模型原话？**
>    - `mini-swe-agent` 走极简路线：直接存模型返回的原始消息字典，只把解析后的 `actions`、花费、未截断的 `raw_output` 等框架私有数据外挂在自定义的 `extra` 键里，发给大模型前再由 `LitellmModel._prepare_messages_for_api()`（见 `src/minisweagent/models/litellm_model.py`）把 `extra` 剥掉。
>    - 带完整记忆系统的通用 Agent 往往会先定义自己的内部消息/事件结构，发请求前再转换成各厂商的格式，这样才能兼容不同模型的工具协议、隔离耗时/花费等系统信息，并方便把早期多轮对话折叠压缩成摘要。
> 3. **`<returncode>` / `<output>` 这类标签算是在做 Memory 吗？**
>    它只做了记忆链路最前端的**单条结果整理与裁剪**：用 `<returncode>`、`<output>`（交互配置 `src/minisweagent/config/mini.yaml` 里也改用 JSON，并在 `default.yaml` / `mini.yaml` 中设定输出达到 `10000` 字符时只给模型保留首尾各 `5000` 字符、把完整 `raw_output` 留在本机 `extra`）来区分状态与正文、防止单次命令输出撑爆上下文。但它还没有“多轮历史压缩/遗忘”和“跨任务长期记忆”（`DefaultAgent.messages` 在单次运行内只增不减，`save()` 只把轨迹存盘供事后查看）。

---

### 零件 3：交卷暗号 `Submitted` 异常

模型不可能一直查下去，需要一个停下来的信号。`mini-swe-agent` 与模型约定：当模型执行一条命令，**退出码等于 `0`**，且**输出第一行去掉首尾空白后正好是 `COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`**，就表示任务结束，后面的输出就是最终交卷内容。

当 `execute_tool_call` 检测到暗号成立时，它直接抛出自定义异常 `Submitted`，把 `role="exit"` 的结束消息甩给最外层。先单独跑通这个异常机制：

```bash
python - <<'PY'
import json
import subprocess


class Submitted(Exception):
    def __init__(self, exit_message: dict):
        self.exit_message = exit_message


def execute_tool_call(tool_call_id: str, arguments_json: str) -> dict:
    args = json.loads(arguments_json)
    result = subprocess.run(args["command"], shell=True, capture_output=True, text=True)
    output = result.stdout + result.stderr
    lines = output.splitlines()
    if result.returncode == 0 and lines and lines[0].strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT":
        submission = "\n".join(lines[1:])
        raise Submitted({
            "role": "exit",
            "content": submission,
            "extra": {"exit_status": "Submitted", "submission": submission},
        })
    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": f"<returncode>{result.returncode}</returncode>\n<output>\n{output}</output>",
    }


try:
    execute_tool_call("call_demo_2", '{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\\necho Done!"}')
except Submitted as e:
    print("捕获到结束信号:", e.exit_message)
PY
```

> **这里的新写法说明**：
> - **`echo`**：终端命令，把后面的文字原样打印出来；`\n` 表示换行。
> - **`class Submitted(Exception):`**：定义一个继承自 Python 内置 `Exception`（异常基类）的新类，这样函数里才能用 `raise` 抛出、外面才能用 `try / except` 接住。
> - **`splitlines()`、`.strip()`、`"\n".join(lines[1:])`**：`splitlines()` 按换行把输出拆成列表；`strip()` 去掉首尾空白；`lines[1:]` 取第 1 行之后的剩余行，再用 `"\n".join(...)` 拼回字符串。

运行后会打印如下输出，确认暗号被识别并转换成了 `role="exit"` 消息：

```text
捕获到结束信号: {'role': 'exit', 'content': 'Done!', 'extra': {'exit_status': 'Submitted', 'submission': 'Done!'}}
```

#### 动手填空：补全零件 3 核心代码

试着补全下面 3 个空位，写出交卷暗号检测与 `Submitted` 异常抛出的核心逻辑：

```python
class Submitted(Exception):
    def __init__(self, exit_message: dict):
        self.exit_message = exit_message

# 紧接在 result = subprocess.run(...)、output = result.stdout + result.stderr 之后：
lines = output.splitlines()
if ___:  # 1. 同时判断：退出码为 0、有输出行、第一行去空白后等于暗号
    submission = ___  # 2. 把第 2 行起的内容用换行符拼回字符串
    ___               # 3. 抛出 Submitted 异常，携带 role="exit" 的字典
```

<details>
<summary>参考答案（点击展开）</summary>

```python
class Submitted(Exception):
    def __init__(self, exit_message: dict):
        self.exit_message = exit_message

lines = output.splitlines()
if result.returncode == 0 and lines and lines[0].strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT":
    submission = "\n".join(lines[1:])
    raise Submitted({
        "role": "exit",
        "content": submission,
        "extra": {"exit_status": "Submitted", "submission": submission},
    })
```

</details>

---

## 4. 把 3 个零件组装起来，跑通真实模型循环

现在把刚才跑通的 3 个零件拼进一个文件 `s01_minimal_loop.py`，补上一个约 25 行的 `run_agent(model_name, task)` 主循环。

同时，既然面对的是**真实大模型**，必须考虑一个真实世界里一定会遇到的问题：**万一某一轮模型只回了一段话，忘了带 `tool_calls`，或者传了非法的工具参数怎么办？**
- 不能让程序直接崩溃；
- 我们往 `messages` 追加一条 `role="user"` 的纠错提示（告诉它“你刚才没有调用 `bash` 工具，请务必调用一次 `bash`”），然后 `continue` 进入下一轮，让真实模型看到反馈后自己改正。

新建 `s01_minimal_loop.py`，填入下面代码并运行 `MSWEA_SILENT_STARTUP=1 python s01_minimal_loop.py`：

```python
import json
import os
import subprocess
import litellm
import minisweagent

BASH_TOOL = {
    "type": "function",
    "function": {
        "name": "bash",
        "description": "Execute a bash command",
        "parameters": {
            "type": "object",
            "properties": {
                "command": {"type": "string", "description": "The bash command to execute"}
            },
            "required": ["command"],
        },
    },
}


class Submitted(Exception):
    def __init__(self, exit_message: dict):
        self.exit_message = exit_message


def execute_tool_call(tool_call_id: str, arguments_json: str) -> dict:
    try:
        args = json.loads(arguments_json)
        command = args["command"]
    except Exception as e:
        return {
            "role": "tool",
            "tool_call_id": tool_call_id,
            "content": f"<returncode>1</returncode>\n<output>参数解析失败: {e}</output>",
        }

    result = subprocess.run(command, shell=True, capture_output=True, text=True)
    output = result.stdout + result.stderr
    lines = output.splitlines()
    if result.returncode == 0 and lines and lines[0].strip() == "COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT":
        submission = "\n".join(lines[1:])
        raise Submitted({
            "role": "exit",
            "content": submission,
            "extra": {"exit_status": "Submitted", "submission": submission},
        })
    return {
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": f"<returncode>{result.returncode}</returncode>\n<output>\n{output}</output>",
    }


def prepare_messages(messages: list[dict]) -> list[dict]:
    # 去掉只给框架自己看的 extra 字段，不发给大模型接口
    return [{k: v for k, v in m.items() if k != "extra"} for m in messages]


def run_agent(model_name: str, task: str, max_steps: int = 8, model_kwargs: dict | None = None) -> list[dict]:
    messages = [
        {
            "role": "system",
            "content": "You are a helpful assistant that interacts with a computer via the bash tool.",
        },
        {
            "role": "user",
            "content": (
                f"Task: {task}\n"
                "Every response MUST call the `bash` tool.\n"
                "When finished, run `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` followed by your final summary."
            ),
        },
    ]

    for step in range(1, max_steps + 1):
        try:
            response = litellm.completion(
                model=model_name,
                messages=prepare_messages(messages),
                tools=[BASH_TOOL],
                **(model_kwargs or {}),
            )
            assistant_msg = response.choices[0].message.model_dump()
            messages.append(assistant_msg)

            tool_calls = assistant_msg.get("tool_calls") or []
            if not tool_calls:
                print(f"[第 {step} 步] 模型未调用工具，发回纠偏提示")
                messages.append({
                    "role": "user",
                    "content": "No tool calls found. Every response MUST include at least one `bash` tool call.",
                })
                continue

            for tc in tool_calls:
                print(f"[第 {step} 步] 执行工具参数: {tc['function']['arguments']}")
                tool_msg = execute_tool_call(tc["id"], tc["function"]["arguments"])
                messages.append(tool_msg)
        except Submitted as e:
            messages.append(e.exit_message)

        if messages[-1].get("role") == "exit":
            break
    else:
        messages.append({"role": "exit", "content": "LimitsExceeded", "extra": {"exit_status": "LimitsExceeded"}})

    return messages


if __name__ == "__main__":
    model_name = os.getenv("MSWEA_MODEL_NAME")
    assert model_name, "请先通过 export MSWEA_MODEL_NAME=... 或 mini-extra config setup 配置模型名"
    api_base = os.getenv("OPENAI_API_BASE") or os.getenv("HOSTED_VLLM_API_BASE") or os.getenv("OLLAMA_API_BASE")
    model_kwargs = {"api_base": api_base} if api_base else {}
    trace = run_agent(model_name, "查看当前工作目录路径和 Python 版本，确认后提交一句话总结。", model_kwargs=model_kwargs)
    print("\n=== 消息轨迹 ===")
    for i, m in enumerate(trace):
        n_calls = len(m.get("tool_calls") or [])
        print(f"[{i}] role={m['role']:9s} | tool_calls={n_calls} | content={m.get('content')!r}")
```

> **这里的新写法说明**：
> - **`model_kwargs: dict | None = None` 与 `**(model_kwargs or {})`**：表示这个参数可以是字典也可以不传（默认为 `None`）；函数里不要把默认参数直接写成 `= {}`（Python 中可变字典作为默认值会在多次调用间共享），所以写成 `None`，传参时再用 `model_kwargs or {}` 在为 `None` 时兜底成空字典。
> - **`{k: v for k, v in m.items() if k != "extra"}`**：Python 的字典推导式，意思是“遍历消息字典里的每对键值 `(k, v)`，只保留键不是 `'extra'` 的那部分组成新字典”。
> - **`continue` 与 `break`**：`continue` 跳过本轮剩余代码，立刻开始下一轮循环；`break` 直接终止整个循环。
> - **`for step in range(1, max_steps + 1): ... else:`**：`range(1, 9)` 生成 `1` 到 `8` 共 8 轮，防止真实模型死循环一直烧费用。`for ... else:` 中的 `else` 只有在循环**没有遇到 `break`、自然跑完所有步数**时才会执行（相当于步数超限兜底）。
> - **`!r` 与 `:9s`**：`!r` 用带引号的原始形式打印文本（里面的 `\n` 会显示为 `\n`，不换行）；`:9s` 让角色名占满 9 个字符宽度方便对齐。

运行后的典型参考输出如下（真实模型每次拆分的步数、命令写法和本机目录都会有所不同，其中 `assistant` 的 `content` 也可能是 `None`）：

```text
[第 1 步] 执行工具参数: {"command": "pwd && python --version"}
[第 2 步] 执行工具参数: {"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho 当前目录为 /path/to/your/cwd，Python 版本为 3.12.x。"}

=== 消息轨迹 ===
[0] role=system    | tool_calls=0 | content='You are a helpful assistant that interacts with a computer via the bash tool.'
[1] role=user      | tool_calls=0 | content='Task: 查看当前工作目录路径和 Python 版本，确认后提交一句话总结。\n...'
[2] role=assistant | tool_calls=1 | content='...'
[3] role=tool      | tool_calls=0 | content='<returncode>0</returncode>\n<output>\n/path/to/your/cwd\nPython 3.12.x\n</output>'
[4] role=assistant | tool_calls=1 | content='...'
[5] role=exit      | tool_calls=0 | content='当前目录为 /path/to/your/cwd，Python 版本为 3.12.x。'
```

跑完后仔细看你的终端输出：
1. 你会看到真实模型先发起 `tool_calls`（例如跑 `pwd` 和 `python --version`），对应的下一条是 `role=tool`；
2. 每次运行的步数和命令都可能不同——如果某一轮模型不小心忘了调工具，你会亲眼看到程序打印“发回纠偏提示”，下一轮模型就乖乖补上 `tool_calls` 了；
3. 如果某次模型同时发出了两条 `tool_calls`（比如同时执行了检查和 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`），你可以观察它是如何一次按顺序走完或被 `Submitted` 打断的。

#### 动手填空：补全第 4 节主循环核心代码

试着补全下面 4 个空位，把“发请求、没调工具纠偏、执行工具、捕获退出信号”串成一个完整循环：

```python
for step in range(1, max_steps + 1):
    try:
        response = litellm.completion(
            model=model_name,
            messages=___,  # 1. 过滤掉 extra 字段再发给模型
            tools=[BASH_TOOL],
            **(model_kwargs or {}),
        )
        assistant_msg = response.choices[0].message.model_dump()
        messages.append(assistant_msg)

        tool_calls = assistant_msg.get("tool_calls") or []
        if not tool_calls:
            messages.append({
                "role": "user",
                "content": "No tool calls found. Every response MUST include at least one `bash` tool call.",
            })
            ___  # 2. 跳过本轮后续代码，直接进入下一轮纠偏

        for tc in tool_calls:
            tool_msg = ___  # 3. 传入工具调用 ID 和参数字符串执行命令
            messages.append(tool_msg)
    except Submitted as e:
        messages.append(e.exit_message)

    if ___:  # 4. 判断最后一条消息是否为结束信号，是则跳出循环
        break
```

<details>
<summary>参考答案（点击展开）</summary>

```python
for step in range(1, max_steps + 1):
    try:
        response = litellm.completion(
            model=model_name,
            messages=prepare_messages(messages),
            tools=[BASH_TOOL],
            **(model_kwargs or {}),
        )
        assistant_msg = response.choices[0].message.model_dump()
        messages.append(assistant_msg)

        tool_calls = assistant_msg.get("tool_calls") or []
        if not tool_calls:
            messages.append({
                "role": "user",
                "content": "No tool calls found. Every response MUST include at least one `bash` tool call.",
            })
            continue

        for tc in tool_calls:
            tool_msg = execute_tool_call(tc["id"], tc["function"]["arguments"])
            messages.append(tool_msg)
    except Submitted as e:
        messages.append(e.exit_message)

    if messages[-1].get("role") == "exit":
        break
```

</details>

> **延伸笔记：复合命令里的交卷暗号、提示词约束与后续分支**
> 1. **暗号靠“提示词 + 环境检测”配合，不靠模型特殊参数**：正式版 `mini-swe-agent` 没有单独定义 `submit` 工具，而是把 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 的规则写进开场 `role="user"` 任务消息（`src/minisweagent/config/mini.yaml` 的 `instance_template`）和格式纠偏模板（`format_error_template`）里，再由环境层 `_check_finished()` 捕获。
> 2. **如果一条 `bash` 命令先执行别的命令、第二条才写 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 会怎样？**
>    只要第一条命令有输出，`lines[0].strip()` 就是第一条命令的结果，**不会触发 `Submitted`**（只有第一条无输出且成功时才仍可能命中）。此时 `execute_tool_call` 会正常返回 `role="tool"` 并把含暗号的输出喂回模型，循环继续；接下来模型通常会自己看懂并**单独重发一次**结束命令，或者误以为已结束而直接回纯文本总结，从而触发“未调工具”纠偏（正式版 `DefaultAgent` 连续出错默认上限 `max_consecutive_format_errors=3` 次后会以 `RepeatedFormatError` 退出）。
> 3. **为什么有的配置写“别合并命令”，有的却写 `&&`？**
>    正因为环境只检查输出首行（正式版 `src/minisweagent/environments/local.py` 的 `_check_finished()` 还会先用 `.lstrip()` 去掉开头空行，比这里极简版更容错），常规交互配置要求“不要和其他命令合并”；而像 `src/minisweagent/config/benchmarks/swebench.yaml` 需要交卷时顺便打印补丁，就必须把 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 放在**第一条**（`echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt`），让暗号稳稳落在 `lines[0]`、后面的内容自动进入 `submission`。

---

## 5. 对照 `mini-swe-agent` 真实源码

现在回看仓库源码，你刚刚亲手写出的 `s01_minimal_loop.py` 几乎就是 `mini-swe-agent` v2 核心代码的精简版：

| 你刚才写的零件 | `mini-swe-agent` 真实对应物 | 所在文件 |
| :--- | :--- | :--- |
| `BASH_TOOL`、`prepare_messages`、`litellm.completion`、空 `tool_calls` 纠偏 | `LitellmModel` 与 `parse_toolcall_actions` / `format_toolcall_observation_messages` | `src/minisweagent/models/litellm_model.py`<br>`src/minisweagent/models/utils/actions_toolcall.py` |
| `execute_tool_call` 中的终端执行与暗号检查 | `LocalEnvironment.execute()` 与 `_check_finished()` | `src/minisweagent/environments/local.py` |
| `Submitted` 异常与“未调工具”纠偏提示 | `InterruptAgentFlow` 异常家族（`Submitted`、`FormatError`、`LimitsExceeded`、`TimeExceeded`） | `src/minisweagent/exceptions.py` |
| `run_agent` 主循环 | `DefaultAgent.run()` / `step()` / `query()` / `execute_actions()` | `src/minisweagent/agents/default.py` |

官方 `docs/advanced/control_flow.md` 里的控制流结构，加上错误处理后就是：

```python
while True:
    try:
        self.step()                     # 1. query() 问模型 + execute_actions() 执行命令
    except FormatError as e:            # 模型没按格式调工具：记账并把纠偏消息加进 messages 继续下一轮
        ...
        self.add_messages(*e.messages)
    except InterruptAgentFlow as e:     # 统一接住 Submitted / LimitsExceeded 等停机异常
        self.add_messages(*e.messages)  # * 把异常里的消息列表拆开逐条传入
    if self.messages[-1].get("role") == "exit":
        break
```

你也可以直接用框架自带的 `DefaultAgent + LitellmModel + LocalEnvironment` 跑同一个任务来印证（提示词模板直接复用 `src/minisweagent/config/mini.yaml`）：

```bash
MSWEA_SILENT_STARTUP=1 MSWEA_COST_TRACKING=ignore_errors python - <<'PY'
import os
import yaml
from minisweagent import package_dir
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.litellm_model import LitellmModel

model_name = os.getenv("MSWEA_MODEL_NAME")
assert model_name, "请先通过 export MSWEA_MODEL_NAME=... 或 mini-extra config setup 配置模型名"
api_base = os.getenv("OPENAI_API_BASE") or os.getenv("HOSTED_VLLM_API_BASE") or os.getenv("OLLAMA_API_BASE")
model_kwargs = {"api_base": api_base} if api_base else {}

config = yaml.safe_load((package_dir / "config" / "mini.yaml").read_text())
agent = DefaultAgent(
    LitellmModel(model_name=model_name, model_kwargs=model_kwargs),
    LocalEnvironment(),
    **config["agent"],
)

result = agent.run("查看当前工作目录路径和 Python 版本，确认后提交一句话总结。")
print("最终结果:", result)
for i, m in enumerate(agent.messages):
    print(f"[{i}] role={m['role']:9s} | tool_calls={len(m.get('tool_calls') or [])} | content={m.get('content')!r}")
PY
```

> **这里的新写法说明**：
> - **`LitellmModel(model_name=model_name, model_kwargs=model_kwargs)`**：在正式的 `mini-swe-agent` 配置里（见 `docs/models/local_models.md`），框架不会自己去猜本地端口，而是统一通过 `model_kwargs` 把 `api_base`、`custom_llm_provider` 等参数透传给 `litellm.completion`；用 `mini` 命令行时，也可以把 `model.model_kwargs.api_base` 和 `model.cost_tracking: "ignore_errors"` 直接写进 YAML 配置文件里。
> - **`MSWEA_COST_TRACKING=ignore_errors`**：如第 2 节说明，对本地或自定义模型跳过内置价格表查询报错（第 2 课会详细讲 `cost_tracking` 与自定义价格表 `LITELLM_MODEL_REGISTRY_PATH`）。
> - **`**config["agent"]`**：Python 的字典解包语法，把 `mini.yaml` 里 `agent` 下面的 `system_template`、`instance_template` 等键值直接作为参数传给 `DefaultAgent`。

运行后的典型参考输出如下（这里只传了 `config["agent"]`，未把 `config["model"]` 传给 `LitellmModel`，因此工具返回沿用 `LitellmModelConfig` 默认的 XML 格式；若额外传入 `mini.yaml` 的 `model.observation_template` 则会变成 JSON；不同模型的步数与总结内容会有所不同）：

```text
最终结果: {'exit_status': 'Submitted', 'submission': '当前工作目录为 /path/to/your/cwd，Python 版本为 3.12.x。\n'}
[0] role=system    | tool_calls=0 | content='You are a helpful assistant that can interact with a computer.\n'
[1] role=user      | tool_calls=0 | content='Please solve this issue: 查看当前工作目录路径和 Python 版本，确认后提交一句话总结。\n...'
[2] role=assistant | tool_calls=1 | content='...'
[3] role=tool      | tool_calls=0 | content='<returncode>0</returncode>\n<output>\n/path/to/your/cwd\nPython 3.12.x\n</output>'
[4] role=assistant | tool_calls=1 | content='...'
[5] role=exit      | tool_calls=0 | content='当前工作目录为 /path/to/your/cwd，Python 版本为 3.12.x。\n'
```

#### 动手填空：用框架组件组装 `DefaultAgent`

试着补全下面 4 个空位，把模型、本地环境与配置文件里的模板组装起来运行：

```python
config = yaml.safe_load((package_dir / "config" / "mini.yaml").read_text())
agent = DefaultAgent(
    ___(model_name=model_name, model_kwargs=model_kwargs),  # 1. 传入真实模型封装类
    ___(),                                                   # 2. 传入本机命令执行环境类
    ___,                                                     # 3. 解包传入 mini.yaml 里的 agent 配置
)
result = agent.___("查看当前工作目录路径和 Python 版本，确认后提交一句话总结。")  # 4. 启动主循环
```

<details>
<summary>参考答案（点击展开）</summary>

```python
config = yaml.safe_load((package_dir / "config" / "mini.yaml").read_text())
agent = DefaultAgent(
    LitellmModel(model_name=model_name, model_kwargs=model_kwargs),
    LocalEnvironment(),
    **config["agent"],
)
result = agent.run("查看当前工作目录路径和 Python 版本，确认后提交一句话总结。")
```

</details>

> **补充说明（不要混淆测试替身和真实协议）**：仓库 `src/minisweagent/models/test_models.py` 里还有一个纯文本 `DeterministicModel`，它只是为了让 `pytest` 单元测试在不联网时跑通而写死回复的替身（并且会把输出伪装成 `role="user"` 而不是 `role="tool"`）。实际使用 `mini-swe-agent` 时，默认走的是本课学到的 `LitellmModel` + 原生 `tool_calls` + `role="tool"`。

> **延伸笔记：不改原函数内部，如何把日志定向打到指定位置（Logging 与 Hook）**
> 工程里一般**不**靠运行时暴力劫持函数内部的某几行语句来插日志（非常脆弱），而是通过三类正式边界来观测：
> 1. **标准 `logging`（Python 内置日志模块）**：`mini-swe-agent` 在 `src/minisweagent/utils/log.py` 定义了统一的根日志器 `"minisweagent"`，默认通过 `RichHandler` 打印到终端，调用 `add_file_handler(path)` 即可把日志定向写入指定文件；`DefaultAgent.add_messages()` 内部已自带 `self.logger.debug(messages)`，把日志级别调到 `DEBUG` 就能记录完整轨迹。
> 2. **继承重写预留的 Hook（钩子，指专门留给外部插逻辑的方法边界）**：`DefaultAgent.query()` 的说明直接写着 `"Override to add hooks."`。框架里的 `InteractiveAgent`（见 `src/minisweagent/agents/interactive.py`）就是继承 `DefaultAgent` 并重写 `add_messages()` 与 `query()`，在方法前后插入终端打印逻辑，而无需改动父类代码。
> 3. **SDK 回调与通用无侵入插桩**：`litellm` 提供 `litellm.callbacks` 可将每次请求与响应自动发往 Langfuse 等可观测平台；主流通用 Agent 框架（如 LangChain、OpenAI Agents SDK、Claude Agent SDK）也都在 LLM 调用和工具执行前后内置了生命周期回调（Callbacks / Lifecycle Hooks），或结合 OpenTelemetry 做统一追踪。

---

## 6. 动手观察与小练习

### 练习 1：破坏 `tool_call_id` 配对会怎样？

- **问题**：在你运行 `s01_minimal_loop.py` 得到的 `trace` 里，核对 `[2] role='assistant'` 里的 `tool_calls[0]['id']` 和 `[3] role='tool'` 里的 `tool_call_id` 是否一致；如果故意把 `execute_tool_call` 正常返回分支里的 `"tool_call_id"` 改成 `"wrong_id"` 再跑（可以把循环末尾打印也加上 `m.get('tool_call_id')` 确认已改生效），接口会有什么反应？
- **提示**：先注意你用的是**商业云端 API**还是**本地推理服务**（如 vLLM）：云端服务通常在网关入口做协议校验；本地服务往往直接把 `messages` 交给模型的 Jinja2 对话模板拼文本，很多开源模板只会渲染 `content`。

<details>
<summary>参考答案（点击展开）</summary>

1. 正常情况下，`[2] role='assistant'` 里每条 `tool_calls[i]['id']` 与紧随其后的 `role='tool'` 消息里的 `tool_call_id` 必须完全一致。
2. 改成 `"wrong_id"` 后会出现两种不同现象：
   - **OpenAI、Anthropic、DeepSeek 等商业云端 API**：服务端严格校验配对，会直接返回 HTTP 400（`litellm.exceptions.BadRequestError`），拒绝继续推理。
   - **本地 vLLM 等推理引擎**：如果模型自带的 Jinja2 对话模板只读取 `role="tool"` 的 `content` 而忽略 `tool_call_id`，请求**不会报错**，模型仍会照常读取返回结果并继续下一步（如果模型之后忘记用 `bash` 交卷、直接输出纯文本总结，则会触发我们代码里的 `"No tool calls found..."` 纠偏提示）。

</details>

### 练习 2：故意让命令失败一次，观察模型如何自救

- **问题**：试着在 `s01_minimal_loop.py` 里给真实模型一个**一定会失败一次**的任务（例如：`"运行 cat not_exist_123.txt 读取文件；如果报错失败，再用 ls 查看当前目录有什么文件，最后交卷总结。"`），观察 `<returncode>1</returncode>` 是如何通过 `role="tool"` 传回模型并让它改换做法的。
- **提示**：不要在任务里写成“若不存在则……”这种带防御暗示的问法，否则模型会直接写出 `if [ -f not_exist_123.txt ]; then ... else echo ...; fi`，走 `else` 分支返回 `<returncode>0</returncode>` 绕过失败实验；另外交卷时如果模型只执行了 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT` 而没在下一行打印总结，`exit` 消息的 `content` 会是空字符串 `''`。

<details>
<summary>参考答案（点击展开）</summary>

1. 第 1 步模型直接执行 `cat not_exist_123.txt`，终端返回非零退出码，`execute_tool_call` 将 `<returncode>1</returncode>` 和 `No such file or directory` 报错拼成 `role="tool"` 消息喂回模型。
2. 第 2 步模型看到 `<returncode>1</returncode>`，知道读取失败，转而调用 `ls` 查看当前目录中的真实文件列表，拿到 `<returncode>0</returncode>` 的结果。
3. 最后一步模型执行 `echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT`（通常附带第二行总结），触发 `Submitted` 异常并把 `role="exit"` 追加进轨迹后退出。

</details>

### 练习 3：为什么用异常做控制流，而不是用 `if / else` 状态变量？

- **问题**：对比你的 `s01_minimal_loop.py` 和 `src/minisweagent/agents/default.py`（以及 `src/minisweagent/exceptions.py`、`docs/advanced/control_flow.md`）：为什么 `DefaultAgent` 要把 `FormatError` 和 `Submitted` 都设计成继承 `InterruptAgentFlow` 的异常，而不是用一堆 `if / else` 状态变量层层往外传递？
- **提示**：顺着 `DefaultAgent.run()` → `step()` → `query()` / `execute_actions()` → `LitellmModel` / `LocalEnvironment` 的调用链想一想：三层函数原本各自的返回值是什么？如果将来要继承 `DefaultAgent` 写子类扩展，哪种方式改动最小？

<details>
<summary>参考答案（点击展开）</summary>

1. **跨三层调用栈直接穿透，不用层层传标志位**：限额检查在 **Agent 层**（`LimitsExceeded` / `TimeExceeded`），格式解析在 **Model 层**（`FormatError`），交卷暗号检测在 **Environment 层**（`Submitted`）。如果不用异常，Model 层和 Environment 层的返回值都得额外包一层 `is_finished`、`has_format_error` 等状态字段，`query()`、`execute_actions()`、`step()` 每一层都要写 `if` 透传。
2. **携带消息信封，统一接入主循环**：所有可控中断统一继承 `InterruptAgentFlow` 并自带 `self.messages`。`DefaultAgent.step()` 保持一行极简代码；`run()` 通过 `except FormatError`（补记账并限制连续出错次数）和 `except InterruptAgentFlow`（统一追加 `e.messages` 并检测 `role="exit"`）集中收口，末尾再用 `finally: self.save(...)` 确保每次都能保存轨迹。
3. **方便子类扩展（官方 `docs/advanced/control_flow.md` 核心理由）**：外部新增自定义环境或模型时，只要抛出继承 `InterruptAgentFlow` 的异常就能接入同一套循环，不用修改父类或中间层的返回结构。

</details>
