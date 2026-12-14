---
title: openai_chat_completions_format
date: 2026-12-14
tags: [AI, Agent, OpenAI]
aliases: []
---

# OpenAI Chat Completions 格式学习笔记

## 0. 先厘清：你要学的是哪个"OpenAI 格式"

OpenAI 现在有两代接口：

- **Chat Completions**（`POST /v1/chat/completions`）——老接口，但**它才是成为行业事实标准的"OpenAI 格式"**。vLLM、Ollama、自建服务（如 `100.64.0.5:9912/v1`）、LiteLLM、Anthropic 兼容层……几乎都实现的是它。**做 agent 框架要学的就是它。**
- **Responses**（`POST /v1/responses`）——OpenAI 新推的接口，官方建议新项目优先用它，但第三方生态支持还不广。

本笔记全部讲 **Chat Completions 格式**（这也是 mini-swe-agent 中 `litellm.completion()` 使用的格式）。

## 1. 一次请求长什么样

用 curl 看最直观：

```bash
curl https://api.openai.com/v1/chat/completions \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $OPENAI_API_KEY" \
  -d '{
    "model": "gpt-4o",
    "messages": [
      {"role": "system", "content": "你是一个简洁的助手"},
      {"role": "user", "content": "1+1等于几？"}
    ],
    "temperature": 0.7,
    "stream": false
  }'
```

请求体核心字段：

| 字段                           | 作用                                    |
| ---------------------------- | ------------------------------------- |
| `model`                      | 模型名（自建服务里就是其部署的模型名）                   |
| `messages`                   | 对话历史数组，**整个协议的灵魂**（见第 2 节）            |
| `tools`                      | 可用工具定义（agent 的关键，见第 4 节）              |
| `tool_choice`                | `auto` / `none` / `required` / 指定某个工具 |
| `temperature` / `max_tokens` | 采样参数、最大生成 token 数                     |
| `stream`                     | `true` 则走 SSE 流式返回                    |

鉴权统一是 HTTP Bearer：`Authorization: Bearer <key>`。

## 2. messages 与角色（role）

消息是一个有序数组，每条是 `{"role": ..., "content": ...}`。四种角色：

- **`system`**：系统指令，最高优先级（新接口里叫 `developer`，语义相同）。相当于函数定义。
- **`user`**：用户输入，优先级低于 system。相当于函数实参。
- **`assistant`**：模型之前的回复。
- **`tool`**：工具执行结果（配合 `tool_call_id`）。

关键点：**模型是无状态的**。它不记得上一轮，每次都要把完整历史（system + user + assistant + tool...）重新发过去，它才能"续上"。这就是 agent 中需要维护 `messages` 列表的原因。

`content` 可以是纯字符串，也可以是内容块数组（多模态时包含 `type: "text"` / `image_url` 等）。

## 3. 响应结构

```json
{
  "id": "chatcmpl-abc123",
  "object": "chat.completion",
  "model": "gpt-4o",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "2",
        "tool_calls": null
      },
      "finish_reason": "stop"
    }
  ],
  "usage": {
    "prompt_tokens": 25,
    "completion_tokens": 1,
    "total_tokens": 26
  }
}
```

要点：

- 真正的内容在 `choices[0].message`。
- `finish_reason` 很重要：`stop`（正常结束）、`tool_calls`（模型要调工具）、`length`（被 max_tokens 截断）、`content_filter`（被安全策略拦截）。
- `usage` 给 token 计数，算钱靠它。自建服务若不在价格表里，mini-swe-agent 才需要设 `cost_tracking: ignore_errors`。

## 4. Tool calling —— agent 的核心（重点）

这是 agent 和普通聊天机器人的分界线。完整流程 5 步：

```
① 带上 tools 定义发请求
② 模型返回 tool_calls（不是文本）
③ 你的代码在本地执行这个工具
④ 把执行结果作为 role=tool 的消息追加进 messages
⑤ 再把完整历史发回模型，得到最终文本答复
```

### 第 1 步：定义工具

```json
"tools": [
  {
    "type": "function",
    "function": {
      "name": "get_weather",
      "description": "查询某地的当前天气",
      "parameters": {
        "type": "object",
        "properties": {
          "location": {"type": "string", "description": "城市名，如 Paris, France"}
        },
        "required": ["location"]
      }
    }
  }
]
```

`parameters` 是标准 JSON Schema。`description` 写得越清楚，模型调用越准。注意 Chat Completions 格式里函数定义**嵌套在 `function` 键下**（Responses 接口则是平铺的，别混）。

### 第 2 步：模型返回 tool_calls

模型觉得需要工具时，`content` 为 `null`，`finish_reason` 为 `tool_calls`：

```json
"message": {
  "role": "assistant",
  "content": null,
  "tool_calls": [
    {
      "id": "call_abc123",
      "type": "function",
      "function": {
        "name": "get_weather",
        "arguments": "{\"location\":\"Paris, France\"}"
      }
    }
  ]
}
```

注意：`arguments` 是**字符串形式的 JSON**，要自己 `json.loads`。一个响应里可能有多个 tool_calls（并行调用）。

### 第 3、4 步：执行并回填

代码解析出 `name` 和 `arguments` 去执行，然后构造 `role: "tool"` 的消息追加：

```json
{"role": "tool", "tool_call_id": "call_abc123", "content": "{\"temp\": 25, \"unit\": \"C\"}"}
```

`tool_call_id` 必须和上面 `tool_calls[].id` 对应，模型靠它知道结果对应哪次调用。

### 第 5 步：回填后再次请求

把完整 `messages`（原始 user + 带 tool_calls 的 assistant + tool 结果）连同 `tools` 再发一次，模型就输出最终文本：`"巴黎现在 25°C。"`。

**这就是 agent 循环的全部秘密**：一个 `while` 循环，判断 `finish_reason == "tool_calls"` 就执行工具、回填、继续；否则结束。mini-swe-agent 干的就是这个事，只不过工具是 `bash`，解析逻辑在 `actions_toolcall.py`。

## 5. 流式（stream=true）

设 `"stream": true` 后，返回不再是单个 JSON，而是一连串 SSE 事件（`data: {...}\n\n`），每个 chunk 里是 `choices[0].delta`（增量片段），最后以 `data: [DONE]` 结束。工具调用的参数也是这样一片片拼出来的。好处是首字延迟低、能实时显示进度。

## 6. 其他你会用到的点

- **结构化输出**：用 `response_format: {"type": "json_schema", ...}` 强制模型输出符合给定 JSON Schema 的数据。
- **多模态**：`content` 数组里放 `{"type": "image_url", "image_url": {"url": "..."}}`。
- **错误**：HTTP 4xx/5xx，JSON 里有 `error.message/type/code`，生产环境记 `x-request-id` 便于排查。

## 7. 与自建端点的关系

`vlm.yaml` 里 `api_base: http://100.64.0.5:9912/v1` + `custom_llm_provider: openai`，意思就是：**用 OpenAI 格式向这个地址发 `/chat/completions` 请求**。只要那个服务实现了上面这套字段（`messages` / `tools` / `tool_calls`），就能被同一套 agent 代码驱动。这正是学这个格式的价值——学一次，所有主流模型和自建服务通吃。

## 来源

- Text generation：https://platform.openai.com/docs/guides/text-generation
- Function calling：https://platform.openai.com/docs/guides/function-calling
- API Overview（鉴权 / 请求头 / 兼容策略）：https://platform.openai.com/docs/api-reference/introduction
