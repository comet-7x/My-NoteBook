---
title: 多写一个字母，为什么反而少了两个 token？
date: 2026-12-31
tags: [AI, RAG]
aliases: [Token 数的非可加性, BPE 合并优先级, 前缀长度的单调性]
---

# 多写一个字母，为什么反而少了两个 token？

读到合并切片的那行 `total += measure(piece)` 时，值得停下来想一想，**把两段拼到一起，原来数过的单位还在吗？**

你在[切片推演](../../personal_development/Comet-Lab/sessions/2026-12-29-01.md)里保留了空格。`"A "` 和 `"B "` 各长 2，拼成 `"A B "` 长 4。Python 的 [`str` 是 Unicode 码点序列](https://docs.python.org/3.13/library/stdtypes.html#text-sequence-type-str)，[`len` 数的是序列元素](https://docs.python.org/zh-cn/3.13/library/functions.html#len)。直接拼接时，左边两个码点和右边两个码点都还在。

假如把你在 [[recursive_character_text_splitter|切分笔记]] 第 3.3 节用的 `len` 换成数 token 的函数，参数仍然是字符串，返回值仍然是整数。那行加法还能照用吗？

## 两个 token 怎么会装不下？

假设一段文本被切成了 `"len"`、`"gt"`、`"h"`。按顺序原样拼接，不加分隔符。每段单独编码都恰好占 **1 个 token**。现在给一个块 **2 个 token** 的预算。

下游会把收到的字符串作为一个整体编码。先猜一下，`len`、`lengt`、`length` 三个候选里，能放进预算的最长前缀是哪一个？

> [!example]- 展开看三次实测
> | 候选文本 | 把各段的计数相加 | 整串重新编码 | 实际占用 |
> |---|---:|---|---:|
> | `len` | 1 | `[len]` | 1 |
> | `lengt` | 2 | `[l][eng][t]` | 3 |
> | `length` | 3 | `[length]` | 1 |
>
> 方括号标出每个 token。按加法，你会送出超限的 `lengt`，还会拒绝放得下的 `length`。

这组结果来自 [tiktoken 0.12.0](https://pypi.org/project/tiktoken/0.12.0/) 的 [`cl100k_base` 编码](https://github.com/openai/tiktoken/blob/0.12.0/tiktoken_ext/openai_public.py#L69-L86)。实验只计算普通文本，换编码要重测。这里借用了你的合并思路，未运行项目代码。

## 分词器为什么拆掉了现成的 `len`？

如果接缝两边都已经各有一个 token，拼起来最多也就两个吧？要保住这两个 token，**下游得沿用你交给它的边界**。

试着先拼接两组编号，再把它们还原成文字重新编码。

```python
import tiktoken

enc = tiktoken.get_encoding("cl100k_base")
encode = enc.encode_ordinary

ids = encode("len") + encode("gt")
print(ids)                       # [2963, 5289]
print(enc.decode(ids))           # lengt
print(encode(enc.decode(ids)))   # [75, 833, 83]

for s in ("len", "gt", "h", "lengt", "length"):
    pieces = [enc.decode_single_token_bytes(i) for i in encode(s)]
    print(s, len(pieces), pieces)
```

两个编号能还原出 `lengt`。一旦只交出这五个字母，原先在哪儿切过就看不见了。再次编码时，分词器把左段的 `en` 和右段的 `g` 合在了一起。

按 [tiktoken 的字节对编码（BPE）教学实现](https://github.com/openai/tiktoken/blob/0.12.0/tiktoken/_educational.py#L21-L34)，先用规则把文本分成若干段，再在段内合并相邻字节。这里的连续英文字母在同一段内，每个字母恰好占一个字节。每轮找出[当前能合并的相邻对，排名数字最小的先合并](https://github.com/openai/tiktoken/blob/0.12.0/tiktoken/_educational.py#L75-L106)。

| 当前分组 | 本轮可合成的项及排名 | 胜出者 |
|---|---|---|
| `l · e · n · g · t` | `le` 273、`en` 268、`ng` 983、`gt` 5289 | `en` |
| `l · en · g · t` | `len` 2963、`eng` 833、`gt` 5289 | `eng` |
| `l · eng · t` | `leng` 和 `engt` 都不在合并表里 | 停止 |

关键是第二轮。**一次跨过接缝的合并，同时拿走了 `len` 需要的 `en` 和 `gt` 需要的 `g`。** 原本能各自配对的 `l` 和 `t` 都落单了。这也解释了为什么“分开数，顶多多算一点”会让超限文本通过。

补上 `h` 又会怎样？在教学实现里，`t` 可以先和 `h` 合成 `th`，随后出现 `eng · th`，再合成 `ength`，最后整个 `length` 成为一个 token。[实际编码器遇到整段已在词表里时可以直接查表](https://github.com/openai/tiktoken/blob/0.12.0/src/lib.rs#L219-L226)。

> [!tip]- 回看你在《Tokenization》里试过的 Egg
> 在上面的循环里试试 `"Egg"` 和 `" Egg"`。前者得到 `[E][gg]`，后者得到 `[ Egg]`。左边多出一个空格，计数从 2 变成了 1。我把每个输入重复编码 100 次，各自的结果都相同。遇到看似随机的变化，可以先用 `repr(s)` 看清空格，再判断两次实验的输入是否相同。

## 合并器究竟要保证什么？

把整串编码得到的 token 数写成 `N(s)`。回到那三行实验，代码里有两处判断值得分开检查。

**第一处是加法。** 若要靠分段相加精确计长，就需要对允许拼接的每一对片段都有 `N(x + y) = N(x) + N(y)`。这叫**可加性**。`len` 和 `gt` 就推翻了这个等式。要保证交付的块不超限，可以先估算，输出前再按下游的编码器对最终字符串计数，包含实际插入的标题、换行和分隔符。超限就缩短并复测。

**第二处是提前停止。** 假如每一步都整串重算，看到 `lengt` 占 3 个 token 就退回 `len`，这次交付的块符合预算。可多试一个字母，`length` 只占 1 个。第一次超限究竟排除了几个候选？

要从“这里超限”推出“后面都超限”，就得排除先超限、再合规的情况。计数随追加内容单调不减时，这个推断成立。这里的计数却是 `1 → 3 → 1`。连[二分查找第一个超限位置](https://pkg.go.dev/sort#Search)所需的真假顺序也被打破了。

给定有限个切点，若确实要找预算内**最长**的前缀，可以从最靠右的切点往回试，每次量完整候选，遇到第一个放得下的就停。所有更长的候选都已经被逐一排除。代价是最坏要把每个候选都编码一遍。

这里的预算只管一段文本。若你在给整个聊天请求留空间，[消息格式和工具定义也可能占用 token](https://developers.openai.com/cookbook/examples/how_to_count_tokens_with_tiktoken)。

## 排版师也会遇到这道加法题

想象你要在一块宽 2800 个字体单位的牌子上排 `AV`。我用本机 Times New Roman 5.01.4x 和 [HarfBuzz 的 Python 接口](https://pypi.org/project/uharfbuzz/0.52.0/)测量横向排版时光标前进的距离。单排 `A` 和 `V` 各前进 1479，分开量要 2958，似乎放不下。

把两字排在一起，开启[字偶距调整（kerning）](https://learn.microsoft.com/en-us/typography/opentype/spec/gpos)，只要 **2694**。关掉它又回到 **2958**。两条斜边之间的空隙让排版师有机会把字排得紧一些。换字体，结果也会变。

排版改变的是间距，BPE 改变的是分组。再遇到 `total += measure(piece)`，可以**固定原文，只移动切点**。同一个 `lengt`，按 `len / gt` 分开数是 `1 + 1`，按 `le / ngt` 分开数是 `1 + 2`。一个不变的整串计数，怎么可能同时等于这两个和？

## 三道自测

三题独立。保留空格，先写下答案再展开。

**1．填两个整数。** 用 `·` 标出 token 之间的边界，`␠` 表示一个空格。已知 `"A B "` 编成 `A · ␠B · ␠`，`"A "` 编成 `A · ␠`，`"B "` 编成 `B · ␠`。窗口原来是 `"A B "`，现在从左侧移除 `"A "`。用旧总数减去移出段的计数得到多少？把剩下的文本重新编码又得到多少？

**2．写出最终分组。** 把各占一个 token 的 `sys` 和 `te` 拼成字符串 `syste`。从单个字母开始，仍按数字小的优先合并。可用的合并结果只有 `st` 267、`yst` 599、`te` 668、`ys` 1065、`ste` 5455、`sys` 7947、`sy` 23707。最后留下哪些 token？按顺序用 `·` 隔开。

**3．填两个前缀和一个次数。** 只允许在下表四处落刀，预算是 1 个 token。从短到长，第一次超限就退回上一个候选，会交付哪个前缀？从长到短，遇到第一个合规候选就停，会交付哪个前缀？后一种方法实际需要测几次？

| 候选前缀 | `tok` | `toke` | `token` | `token.` |
|---|---:|---:|---:|---:|
| 整串计数 | 1 | 2 | 1 | 2 |

> [!tip]- 只看卡住的那一题
> 1. 原来和 `B` 在同一个 token 里的空格，被谁带走了？
> 2. 先圈出 `st`，再比较它和左右邻居各自组合的优先级。
> 3. 在每个表格数字下面写“能放”或“超限”，用手指从两端各走一次。

> [!success]- 核对答案
> 1. **1、2**。旧账是 `3 - 2 = 1`。移除的空格曾和 `B` 在一起，剩下的 `"B "` 要重新分成 `B · ␠`。
> 2. **`s · yst · e`**。第一轮是 `s · y · st · e`，第二轮的 `yst` 599 比 `ste` 5455 和 `sy` 23707 都优先。再无可合并项。
> 3. **`tok`、`token`、2 次**。从左边在 `toke` 处停下会漏掉后一个可行解。从右边测完 `token.` 和 `token`，已经排除了唯一更长的候选。

---

## 相关笔记

**分词规则怎样影响切片的长度判断**

- [[Tokenization|空格、大小写和分词边界]]
- [[recursive_character_text_splitter|合并时累加长度，滑动窗口时扣除长度]]
