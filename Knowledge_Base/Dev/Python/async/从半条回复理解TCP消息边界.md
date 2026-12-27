---
title: 服务端明明报错，客户端为什么正常返回？
date: 2026-12-27
tags: [Dev, Python, async]
aliases: [TCP 消息边界, 字节流分帧, 用蜕变测试检查流式解析]
---

# 服务端明明报错，客户端为什么正常返回？

假设你正在追查任务 C。服务端收到了 `fail`，按约定发回错误消息，客户端的任务监视器却显示任务正常返回。你会先去查 `gather` 怎么处理异常吗？

有个更早的问题值得先查。**客户端执行到 `raise` 了吗？**

你在[异步自测](../../../personal_development/Comet-Lab/practice/day-00/Day0-异步编程自测.md)里已经排出了五条请求各自的起止时间。这次把时间线放大到一条回复内部。**同一串字节按原顺序到达，只要都在限时内，换个地方切开，解析出的消息和业务判断就应该保持不变。**

## 把切口移到空格后面

假设你的 [TCP 服务端](../../../personal_development/Comet-Lab/practice/day-00/server.py)一次读到了完整的 `fail`，它就会写出 `b"server error\n"`。[客户端](../../../personal_development/Comet-Lab/practice/day-00/client.py)的 `request` 只读一次。下面略去了日志和清理代码。

```python
response = await asyncio.wait_for(reader.read(1024), timeout=3)
response_text = response.decode().strip()
if response_text == "server error":
    raise ValueError(f"{name} 收到服务端错误")
return response_text
```

现在让第一批数据恰好停在空格后面，`b"error\n"` 稍后才到。如果第一行已经把 `b"server "` 赋给了 `response`，剩下哪一行还会等后半句？

> [!tip]- 先预测返回值，再展开
> `strip()` 去掉末尾的空格，留下 `"server"`。相等判断为假，函数直接返回这个字符串。整条路径上没有产生 `ValueError`，自然也没有这个异常可供 `gather` 传播。

这次读取完全符合约定。[Python 3.13 的 `StreamReader.read` 文档](https://docs.python.org/zh-cn/3.13/library/asyncio-stream.html#asyncio.StreamReader.read)规定，参数为正时，缓冲区里有一个字节就可以返回，`1024` 只规定了上限。三秒限额约束的是这一次读取。七个字节已经足以让它结束。

服务端明明只调用了一次 `write`，为什么能分两次读？TCP 交给应用的是[有序字节流](https://www.rfc-editor.org/rfc/rfc9293.html#section-2.2)。[RFC 9293 第 3.7 节](https://www.rfc-editor.org/rfc/rfc9293.html#section-3.7) 明确说明，TCP 不保证读写边界对齐。把 `1024` 改成一百万，也没有告诉接收方这句话在哪里结束。

## 两个短点能拼出几个字母？

听到两个短点，你会抄成一个 `I`，还是两个 `E`？

按[国际电联《国际摩尔斯电码》附件 1，第 I 部分第 1.1.1、2.2–2.3 节](https://www.itu.int/dms_pubrec/itu-r/rec/m/R-REC-M.1677-1-200910-I%21%21PDF-E.pdf#page=4)，中间停一个点的时长，两个点属于同一字母，记作 `I`。停三个点的时长，就要分开，记作 `EE`。停顿本身就是电码的一部分。

如果给客户端加一句「连续 50 毫秒没收到新字节，就当这句话说完了」，能照搬这个办法吗？只要后半句在第 51 毫秒才到，客户端就会提前交卷。在这两个程序之间，短暂的沉默没有约定好的含义。

双方需要约定怎样从连续的字节中认出一条完整消息，这叫**分帧**。再看服务端写出的 `b"ok\n"`、`b"slow done\n"` 和 `b"server error\n"`。三句长短不同，末尾都有同一个字节 `\n`。

## 让换行符说了算

约定这三种短回复的正文都不含换行，每条回复必须以一个 `\n` 结束。这样，第一次只收到 `b"server "` 就继续等。即使已经拼出了 `server error`，也要等最后那个换行。

[`readuntil(b"\n")`](https://docs.python.org/zh-cn/3.13/library/asyncio-stream.html#asyncio.StreamReader.readuntil) 会读到第一个换行，连它一起返回，后面的字节留给下次读。如果对端已经结束发送（EOF），换行仍没出现，它会抛出 `IncompleteReadError`。这时可以从 `partial` 取出残片用于排查。若连接还开着、迟迟没有换行，外层的 [`wait_for`](https://docs.python.org/zh-cn/3.13/library/asyncio-task.html#asyncio.wait_for) 仍然管着这次等待的时限。

> [!warning] 请求方向也能直接这么改吗？
> 客户端发的是 `payload.encode()`，`"fail"` 后面没有换行。若只让服务端等换行，客户端又在等回复，双方就会互等，直到客户端读超时。要让请求也按行传输，两端得一起约定并执行这条规则。

## 同一句话，换几种切法才够？

先挑一个最省事的反例。把切口从最后一个字母之后，向左移一个字节。下面是用 Python 3.13.15 调用你练习里的 `task_c()` 得到的结果。每行中，第一批都先交给读取方处理，剩余字节随后到达。

| 第一批可读字节 | 随后到达 | 原来的单次读取 | 等到换行再判断 |
|---|---|---|---|
| `b"server error\n"` | 无 | 抛出 `ValueError` | 抛出 `ValueError` |
| `b"server error"` | `b"\n"` | 抛出 `ValueError` | 抛出 `ValueError` |
| `b"server erro"` | `b"r\n"` | 返回 `"server erro"` | 抛出 `ValueError` |

第二行最容易骗过测试。即便客户端根本没等换行，错误文本也已经碰巧齐了。**想检验它是否真的在等换行，可以把第二行的换行换成 EOF。** 这时按约定应该报告消息不完整，哪怕眼前的文字看起来再完整。

> [!example]- 这 13 个字节有多少种切法？展开看复测范围
> 相邻字节间有 12 个空隙，每处都可切、可不切，合计 $2^{12}=4096$ 种。用服务端在完整收到 `fail` 后写出的字节作输入，在内存中用 `StreamReader.feed_data` 逐块送入，每送一块都让读取任务运行。原版只在第一块长 12 或 13 字节的两种切法下抛出 `ValueError`。对照组只在内存副本中把 `read(1024)` 换成 `readuntil(b"\n")`，4,096 种都抛出了预期的 `ValueError`。
>
> 这次实验控制的是读取方何时能看见哪些字节。真实网络中各种切法的出现概率未知，不能把 4,094 除以 4,096 当成故障率。

这用到了[蜕变测试（Segura 等，2016，第 2 节）](https://eprints.whiterose.ac.uk/110335/1/segura16-tse.pdf#page=3)的思路。拿一个已知输入，做一次有明确预期的变换，再比较两次输出之间的关系。这里变的是切口，应该保持相同的是业务结果。

如果一个函数永远返回 `"ok"`，它也能通过「所有切法结果相同」这项检查。所以要保留两条断言。先确认完整输入会触发预期异常，再确认移动切口不会改变这个判断。

## 换成模型的流式回答

你的 [[Knowledge-Agent知识库助手接口文档|Knowledge-Agent 接口文档]] 里有个 `SEND_COMMON_CONTENT` 事件。假设接收端已经看到了完整的 `event` 行和一行能成功解析的 JSON 数据。`data` 行的换行符到了，下一行还没到。现在就可以把内容交给界面吗？

还得等到空行。按 [HTML 标准的 SSE 解析规则](https://html.spec.whatwg.org/multipage/server-sent-events.html#event-stream-interpretation)，同一事件可以有多行 `data`，各行的值用换行连接。如果在空行出现前字节流就结束了，解析器会丢弃尚未完成的事件。

这次，换行只能证明一行结束。**想知道能否交付，先说清楚你等的是一行、一个事件，还是整轮回答。** 接口里还有单独的 `SEND_CHAT_END`，它才表示对话结束。

## 三道自测

各题独立，假设所有数据和题中提到的 EOF 都在限时内到达。先写答案，再展开提示或核对。

1. **单选**　服务端只发出 `b"ok"` 就正常结束发送，没有换行。原客户端第一次读到全部两个字节。若分别用原版和上文的 `readuntil` 版处理，结果是哪一组？A. 两版都返回 `"ok"`　B. 原版返回 `"ok"`，后者抛出 `IncompleteReadError`　C. 原版返回 `"ok"`，后者抛出 `TimeoutError`
2. **填两段正文和一段字节**　另一条长连接允许连续回复多条消息，仍以 `\n` 结尾。依次收到 `b"o"`、`b"k\nserver er"`、`b"ror\nok"`，随后 EOF。连续用 `readuntil(b"\n")` 读取，前两条完整消息的正文依次是什么？第三次读取异常里的 `partial` 是哪些字节？
3. **填三个整数和一个字符串**　一个初始为空的 SSE 解析器依次收到三块已解码文本 `"data: 甲\n"`、`"data: 乙\n\ndata: 丙\n"`、`"\n"`。每块处理完时，累计派发了几次事件？第一个事件的 `data` 字符串是什么？

> [!tip]- 卡住时看一眼
> 把三块连写，保留所有 `\n`。第 2 题给每个换行画圈，第 3 题只给空行画圈。最后再把三块的边界标回来。

> [!success]- 做完再核对
> 1. **B**。EOF 已经到达，读取方知道不会再有换行，无须等到超时。
> 2. **`"ok"`、`"server error"`、`b"ok"`**。最后两个字节和第一条正文完全一样，却少了证明消息完整的换行。
> 3. **0、1、2，`"甲\n乙"`**。第二块里的第一个空行结束了前两行共同组成的事件。丙要等第三块的空行才能派发。

---

## 相关笔记

**判断一条回复何时可以交付**

- [[Knowledge-Agent知识库助手接口文档|Knowledge-Agent 的 SSE 事件与对话结束标志]]
- [[从超时日志理解右删失|超时截止时，日志能证明什么？]]
