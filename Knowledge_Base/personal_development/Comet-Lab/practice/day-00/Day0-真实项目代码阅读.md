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
    %% 定义节点
    Start(["开始"])
    Input["输入原始文本text"]
    Judge{"是否为空文本或纯空白文本"}
    Split["递归切片<br/>self._split_range()"]
    Process["组装list[ChunkDraft]"]
    Success["返回list[ChunkDraft]"]
    Success_Empty["返回[]"]
    Finish(["结束"])

    %% 定义执行关系
    Start --> Input
    Input --> Judge
    Judge -->|是| Success_Empty
    Judge -->|否| Split
    Split --> Process
    Process --> Success
    
    Success_Empty --> Finish
    Success --> Finish
```
## 4. 状态变化
1. `split`函数创建了哪些新的局部对象：`text.strip()`
2. `split`函数创建了哪些新的对象：`list[ChunkDraft]`
3. `split`函数创建了哪些新的局部变量：`spans`（生命周期是`split`函数），`ordinal`和`span`（生命周期是`split`函数，不是for循环，因为for循环结束后，会保留最后一次循环的值）
4. 执行 `split`函数前后，传入的原始文本没有发生变化，因为字符串是不可变对象
5. 执行 `split()` 前后，`RecursiveChunker` 实例自身的属性没有发生变化，因为内部的函数没有做可以影响`RecursiveChunker` 实例自身的属性的操作

## 5. 外部依赖

## 6. 异常处理

## 7. 存在意义与设计理由

## 8. 自我评价

- 实际耗时：
- 哪些部分能够独立理解：
- 哪些部分需要查阅资料：
- 哪些部分仍然无法理解：
- 是否借助了 AI：

