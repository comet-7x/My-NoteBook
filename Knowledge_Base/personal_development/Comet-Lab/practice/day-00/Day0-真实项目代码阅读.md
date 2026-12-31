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
### 4.1 局部变量及其作用域
1. spans（作用域为`split`函数）
2. 

### 4.2 新对象的创建
1. 可能新增的对象：`text.strip()`（当text不为空字符串/纯空字符串，并且文本开头/结尾出现了多余空格时），`[]`（当第一个if判断生效时），`list[ChunkDraft]`（内部的每个ChunkDraft都是一个对象，外部的列表也是一个对象）

### 4.3 对输入数据及实例状态的影响
1. 执行 `split`函数前后，对传入的原始文本输入数据没有发生变化，因为字符串是不可变对象
2. 执行 `split()` 前后，`RecursiveChunker` 实例自身的属性有没有发生变化需要具体查看这个函数内部嵌套的每个函数

## 5. 外部依赖

## 6. 异常处理

## 7. 存在意义与设计理由

## 8. 自我评价

- 实际耗时：
- 哪些部分能够独立理解：
- 哪些部分需要查阅资料：
- 哪些部分仍然无法理解：
- 是否借助了 AI：

