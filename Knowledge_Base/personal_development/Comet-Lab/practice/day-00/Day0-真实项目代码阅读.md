---
title: Day 0 编程基础自测
date: 2026-12-27
tags:
  - Dev
  - Python
  - Comet-Lab
aliases:
  - Day 0 真实项目代码阅读
---

# Day 0 任务三：真实项目代码阅读

## 基本信息

- 项目名称：`comet-rag`
- 模块名称：`comet_rag/engines/chunkers/recursive.py/RecursiveChunker`
- 函数名称：`split()`
- 函数用途：对输入的文本进行递归切片，切成多份`ChunkDraft`
- 是否曾借助 AI 编写：最开始的`RecursiveChunker`模块是照搬别人的写法，然后让AI带着我完善，后续完全是AI去完善写的。

## 1. 调用关系
在`comet_rag/engines/pipelines/hooks.py`文件中的`_default_document_chunk`函数中，当`document.blocks`为空时，直接调用`RecursiveChunker.split()`函数去对`document.markdown`文本内容进行切片；

## 2. 输入与输出
输入：`document.markdown`
输出：`list[ChunkDraft]`

## 3. 内部执行流程
```mermaid
flowchart TB
	subgraph 输入校验阶段
		direction TB
		A["输入text"]
		B["text非空判断"]
        A --> B
    end
    
    subgraph 文档切片阶段
	    direction TB
	    C["self._select_separator() 选择分隔符"]
	    D{"提取一级分割符"}
	    E["self._fixed._split_spans
	    固定大小切片"]
	    F["递归字符串分割"]
	    G["self._split_on_separator()
		    按照一级分割符切出候选索引列表"]
	    B -.-> C
	    C --> D
	    D --空--> E
	    D --不为空--> F
	    F --> G
	    subgraph 递归索引切片阶段
		    H["循环候选索引列表"]
		    I{"判断当前索引所对应的文本是否小于self.chunk_size"}
		    J{"是否有切片结果候选者列表"}
		    K{"是否有多余分割符"}
		    L["加入切片结果候选者列表"]
		    M["self._merge_spans
		    合并切片结果候选者列表并加入正式切片结果列表"]
		    N["self._fixed._split_spans
		    固定大小切片"]
		    O["清除结果候选者列表"]
		    P["self._fixed._split_spans
		    固定大小切片"]
		    G -.-> H
			H --> I
			I --是--> L
			L --> H
			I --否--> J
			J --是--> M
			M --> O
			J --否--> K
			K --是--> H
			K --否--> P
	    end
    end
    subgraph 结果返回阶段
	    direction TB
	    Q{"是否有切片结果候选者列表"}
	    R["self._merge_spans
	    合并切片结果候选者列表并加入正式切片结果列表"]
	    S["返回正式切片结果列表"]
	    T["拼装为list[ChunkDraft]"]
	    Q --是--> R
	    R --> S
	    Q --否--> S
	    S --> T
	    
	end
```

```mermaid
flowchart TB
    %% 定义节点
    Start(["开始"])
    Input["输入账号和密码"]
    Check{"验证是否通过"}
    Success["进入首页"]
    Failed["提示登录失败"]
    Finish(["结束"])

    %% 定义执行关系
    Start --> Input
    Input --> Check
    Check -->|是| Success
    Check -->|否| Failed
    Success --> Finish
    Failed --> Finish
```
## 4. 状态变化

## 5. 外部依赖

## 6. 异常处理

## 7. 存在意义与设计理由

## 8. 自我评价

- 实际耗时：
- 哪些部分能够独立理解：
- 哪些部分需要查阅资料：
- 哪些部分仍然无法理解：
- 是否借助了 AI：

