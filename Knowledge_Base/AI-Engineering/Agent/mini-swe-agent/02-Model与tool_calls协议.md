---
title: 02 · Model 与 tool_calls 协议
date: 2026-12-17
tags: [AI, Agent, mini-swe-agent, 第2课, tool_calls, litellm]
aliases: []
---

# 第 2 课：Model 与 tool_calls 协议

> 参考资料：`docs/models/local_models.md` · `docs/models/troubleshooting.md` · `docs/advanced/v2_migration.md`

## 1. 从纯文本模式到原生 `tool_calls`

第 1 课使用的测试模型 `DeterministicModel` 按“纯文本模式”工作：模型直接把回复写在文字正文里，框架把命令输出当成 `role="user"` 喂回去（对应源码 `src/minisweagent/models/utils/actions_text.py`）。

从 `mini-swe-agent` v2.0 开始，默认使用的 `LitellmModel`（`src/minisweagent/models/litellm_model.py`）改用了大模型原生支持的 **`tool_calls`（工具调用）协议**（对应源码 `src/minisweagent/models/utils/actions_toolcall.py`）：

1. **发请求时附上工具说明书**：每次调用模型接口时，框架会通过 `tools=[BASH_TOOL]` 把唯一可用的工具定义发给模型。`BASH_TOOL` 是一段 JSON Schema（用来描述工具名称、参数类型和必填项的说明书），规定工具名叫 `"bash"`，必须提供一个字符串参数 `"command"`。
2. **模型返回结构化的调用请求**：模型不再自己拼 Markdown 代码块，而是直接返回 `tool_calls` 列表，里面每一项都包含：
   - **`id`**：这次工具调用的唯一编号（后续会作为 `tool_call_id`）；
   - **`function.name`**：要调用的工具名（应为 `"bash"`）；
   - **`function.arguments`**：一段 JSON 格式的字符串（记录要传入的参数，例如 `'{"command": "pwd"}'`）。
3. **执行完用 `role="tool"` 对应回去**：命令在 `Environment` 执行后，框架不再用 `"user"` 假装用户说话，而是生成一条 `role="tool"` 的消息，并附上同一个 `tool_call_id`。

---

## 2. 运行一个 `tool_calls` 版的 2 步例子

仓库里还提供了专用于测试原生工具调用流程的离线模型 `DeterministicToolcallModel` 和辅助函数 `make_toolcall_output`（位于 `src/minisweagent/models/test_models.py`）：

- `make_toolcall_output(正文, tool_calls列表, actions列表)` 中的三个参数分别是：
  - `正文`：可以传 `None`（在 Python 里表示“空值 / 没有文本内容”），因为模型只调用工具时不一定要说话；
  - `tool_calls列表`：模拟大模型返回的原生调用请求（带 `id`、`type`、`function`）；
  - `actions列表`：模拟已经解析出来的命令字典列表，每条都带有对应的 `tool_call_id`。

在已安装 `mini-swe-agent` 的 Python 环境中运行下面命令（与第 1 课一样，`MSWEA_SILENT_STARTUP=1` 屏蔽启动提示，用 `python - <<'PY' ... PY` 直接执行多行代码；若使用 `uv` 或虚拟环境，把 `python` 换成 `uv run python` 或你的解释器路径）：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
from minisweagent.agents.default import DefaultAgent
from minisweagent.environments.local import LocalEnvironment
from minisweagent.models.test_models import DeterministicToolcallModel, make_toolcall_output

model = DeterministicToolcallModel(outputs=[
    make_toolcall_output(
        None,
        [{"id": "call_1", "type": "function", "function": {"name": "bash", "arguments": '{"command": "pwd"}'}}],
        [{"command": "pwd", "tool_call_id": "call_1"}],
    ),
    make_toolcall_output(
        None,
        [{"id": "call_2", "type": "function", "function": {"name": "bash", "arguments": '{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\\necho Done!"}'}}],
        [{"command": "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT\necho Done!", "tool_call_id": "call_2"}],
    ),
])

agent = DefaultAgent(
    model,
    LocalEnvironment(),
    system_template="You are a helpful coding assistant.",
    instance_template="Task: {{task}}",
)
print("最终结果:", agent.run("看看当前目录"))
for i, m in enumerate(agent.messages):
    print(f"[{i}] role={m['role']:9s} | tool_call_id={m.get('tool_call_id')} | has_tool_calls={bool(m.get('tool_calls'))} | content={m['content']!r}")
PY
```

### 代码里的写法说明

- **`bool(m.get('tool_calls'))`**：`bool(...)` 把值转成布尔值（`True` 或 `False`），这里用来判断这一条消息是否带有工具调用列表，避免把整段 `tool_calls` 字典全打印出来占满屏幕。

运行后输出（其中工作目录用 `/path/to/your/cwd` 代替）：

```text
最终结果: {'exit_status': 'Submitted', 'submission': 'Done!\n'}
[0] role=system    | tool_call_id=None | has_tool_calls=False | content='You are a helpful coding assistant.'
[1] role=user      | tool_call_id=None | has_tool_calls=False | content='Task: 看看当前目录'
[2] role=assistant | tool_call_id=None | has_tool_calls=True | content=None
[3] role=tool      | tool_call_id=call_1 | has_tool_calls=False | content='<returncode>0</returncode>\n<output>\n/path/to/your/cwd\n</output>'
[4] role=assistant | tool_call_id=None | has_tool_calls=True | content=None
[5] role=exit      | tool_call_id=None | has_tool_calls=False | content='Done!\n'
```

对比第 1 课，关键变化就在 `[2]` 和 `[3]`：
- `[2]` 是 `assistant`，它的 `content` 是 `None`，真正要跑的命令在 `tool_calls` 里，编号为 `call_1`；
- `[3]` 的角色不再是 `"user"`，而是 **`"tool"`**，并且身上挂着 **`tool_call_id="call_1"`**。

**为什么一定要有 `tool_call_id` 配对**：主流大模型接口（OpenAI、LiteLLM 等）有一条硬性校验规则——上一条 `assistant` 消息发起了几个 `tool_calls`，紧跟在后面的消息就必须包含对应数量的 `role="tool"` 回复，且每个 `tool_call_id` 都要能对上号，否则接口会直接报错拒收。

---

## 3. `returncode: -1` 与 `"action was not executed"` 从哪来

明白了“每个 `tool_call_id` 都必须有一个 `role="tool"` 回复”后，再看 `format_toolcall_observation_messages()`（位于 `src/minisweagent/models/utils/actions_toolcall.py`）就很容易理解了。

如果模型一轮返回了 2 条工具调用，但实际只执行了前 1 条（例如在交互模式下用户中途跳过了第二条命令），那么实际执行结果 `outputs` 只有 1 项，少于待执行命令 `actions` 的 2 项。为了不让第二个 `tool_call_id` 悬空导致下次请求模型报错，框架会用固定占位数据补齐缺少的输出：

```python
{"output": "", "returncode": -1, "exception_info": "action was not executed"}
```

运行下面这段代码可以直接看到补齐效果：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
from minisweagent.models.utils.actions_toolcall import format_toolcall_observation_messages

obs = format_toolcall_observation_messages(
    actions=[
        {"command": "pwd", "tool_call_id": "call_1"},
        {"command": "ls", "tool_call_id": "call_2"},
    ],
    outputs=[{"output": "/path/to/your/cwd\n", "returncode": 0}],
    observation_template="<returncode>{{output.returncode}}</returncode>\n<output>\n{{output.output}}</output>",
)
for m in obs:
    print(m["role"], m["tool_call_id"], m["extra"]["returncode"], repr(m["extra"]["exception_info"]))
PY
```

输出：

```text
tool call_1 0 None
tool call_2 -1 'action was not executed'
```

所以当你在轨迹里看到 `returncode: -1` 和 `action was not executed` 时，它**不是系统命令跑出了 `-1` 退出码**，而是框架给“未执行的那条 `tool_call`”填的占位返回。

---

## 4. 格式出错怎么办：`FormatError` 计费与超限熔断

模型并不总是乖乖按规定格式回复。`parse_toolcall_actions()`（`src/minisweagent/models/utils/actions_toolcall.py`）负责解析模型返回的 `tool_calls`，遇到下面任何一种情况都会主动抛出 `FormatError`（与第 1 课的 `Submitted` 一样，继承自 `InterruptAgentFlow`）：

1. 模型一条 `tool_calls` 都没返回（例如只回复了一段普通闲聊文字）；
2. `function.arguments` 不是合法的 JSON 字符串（无法用 `json.loads` 解析）；
3. `function.name` 不是 `"bash"`（模型幻觉出了一个不存在的工具名）；
4. 解析后的参数字典里缺少 `"command"` 字段。

用下面代码可以直接复现空 `tool_calls` 触发 `FormatError`（`try ... except` 用来在代码里接住预期的异常，避免脚本直接报错中断）：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
from minisweagent.exceptions import FormatError
from minisweagent.models.utils.actions_toolcall import parse_toolcall_actions

try:
    parse_toolcall_actions([], format_error_template="{{ error }}")
except FormatError as e:
    print("FormatError:", e.messages[0])
PY
```

输出：

```text
FormatError: {'role': 'user', 'content': 'No tool calls found in the response. Every response MUST include at least one tool call.', 'extra': {'interrupt_type': 'FormatError'}}
```

### 格式错了为什么还要算钱，又怎么防止死循环

对照 `src/minisweagent/models/litellm_model.py`（`LitellmModel.query`）和 `src/minisweagent/agents/default.py`（`DefaultAgent.run`），整个处理链条分三步：

1. **先发请求算钱，再解析动作**：`LitellmModel.query()` 收到接口返回后，先调用 `self._calculate_cost(response)` 算出本次花费，再去调用 `self._parse_actions(response)`。如果解析抛出 `FormatError`，它依然会把 `cost` 和原始 `response` 塞进 `e.messages[0]["extra"]` 再继续往上抛。
2. **补记花费并记录连续出错次数**：`DefaultAgent.run()` 用 `except FormatError as e:` 接住异常后，会手动执行 `self.cost += e.messages[0].get("extra", {}).get("cost", 0.0)` 把这笔钱记入总账（防止格式错的调用逃过 `cost_limit` 预算限制），同时让 `self.n_consecutive_format_errors` 加 `1`。
3. **连续超限熔断**：如果连续出错次数达到 `max_consecutive_format_errors`（默认 `3` 次），`DefaultAgent` 会额外追加一条 `role="exit"`、内容为 `"RepeatedFormatError"` 的消息，触发外层 `break` 停机；如果还没达到上限，就只把 `role="user"` 的错误提示放进 `messages` 让模型下一轮纠正（只要下一轮正常走通一次，连续错误计数就会重置为 `0`）。

---

## 5. 自建模型配置：为什么常需要 `cost_tracking: ignore_errors`

`LitellmModel` 底层使用 **LiteLLM**（一个把 OpenAI、Anthropic、Gemini 以及本地部署服务统一包装成同一套 `litellm.completion(...)` 接口的 Python 库）。

每次收到模型回复后，`LitellmModel._calculate_cost()` 默认会调用 `litellm.cost_calculator.completion_cost(...)`，根据 `model_name` 去 LiteLLM 内置的价格表里查单价并算出这次请求花了多少美元。

如果你接的是自己部署的模型（如 vLLM、Ollama）或第三方自定义网关/视觉模型（VLM），很容易遇到以下报错（见 `docs/models/local_models.md` 与 `docs/models/troubleshooting.md`）：

- 模型名称不在 LiteLLM 内置价格表里，抛出未映射错误（`This model isn't mapped yet`）；
- 模型名称没有带提供商前缀（例如直接写了 `my-model` 而不是 `openai/my-model`），LiteLLM 识别不出属于哪个提供商。

运行下面这个离线小实验，就能直接对比默认模式和开启 `cost_tracking="ignore_errors"` 后的行为（这里用 Python 标准库 `types.SimpleNamespace` 临时捏一个带 `.model` 和 `.usage` 属性的假返回对象，省去专门写一个类）：

```bash
MSWEA_SILENT_STARTUP=1 python - <<'PY'
from types import SimpleNamespace
from minisweagent.models.litellm_model import LitellmModel

fake_resp = SimpleNamespace(model="openai/my-custom-vlm", usage=None)
try:
    LitellmModel(model_name="openai/my-custom-vlm")._calculate_cost(fake_resp)
except RuntimeError as e:
    print("默认计费报错:", str(e).splitlines()[0])

print("忽略计费错误:", LitellmModel(model_name="openai/my-custom-vlm", cost_tracking="ignore_errors")._calculate_cost(fake_resp))
PY
```

运行后，第一段默认配置会记录一条错误日志并抛出 `RuntimeError`（提示未映射模型）；第二段加上 `cost_tracking="ignore_errors"` 后不再报错，直接返回：

```text
忽略计费错误: {'cost': 0.0}
```

结合官方文档 `docs/models/local_models.md`，接入自建或本地兼容 OpenAI 接口的模型时，YAML 配置里通常需要关注两组配置：

```yaml
model:
  model_name: "my-custom-vlm"
  model_kwargs:                    # 会原样透传给 litellm.completion(...)
    custom_llm_provider: "openai"  # 按 OpenAI 兼容协议发送请求
    api_base: "https://your-endpoint/v1"  # 自定义服务地址
  cost_tracking: "ignore_errors"   # 找不到价格时不报错，记为 0.0 美元
```

- 如果不想改具体某个 YAML，也可以用环境变量 `MSWEA_COST_TRACKING="ignore_errors"` 全局开启；
- 如果你确实需要准确统计自定义模型的美元花费，则不选 `ignore_errors`，而是按 `docs/models/local_models.md` 准备一份 LiteLLM 格式的模型注册表 JSON 文件，通过 `litellm_model_registry`（或环境变量 `LITELLM_MODEL_REGISTRY_PATH`）传给模型。

---

## 6. 小练习

1. 在原生 `tool_calls` 模式下，命令执行结果是用什么 `role` 传回给模型的？它必须和 `assistant` 消息里的哪个字段一一配对？
2. 轨迹里出现 `returncode: -1` 和 `action was not executed`，说明这条命令运行失败了吗？它实际上是什么情况？
3. 在自建模型的 YAML 配置里写上 `cost_tracking: "ignore_errors"`，它能解决“接口连不上”的问题吗，还是只解决“算花费查不到模型价格”的问题？
4. 模型连续 3 次返回空 `tool_calls`，`self.cost` 会把这 3 次的费用算进去吗？循环最终会在什么 `exit_status` 下退出？
