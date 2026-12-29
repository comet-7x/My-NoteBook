def example_1():
    # 准备两条消息字典
    m1 = {"role": "user", "content": "hi"}
    m2 = {"role": "assistant", "content": "ok"}

    # 1. append 接收列表 [m1, m2]
    lst1 = []
    lst1.append([m1, m2])
    print("1. append([m1, m2]) →", lst1)

    # 2. extend 接收列表 [m1, m2]
    lst2 = []
    lst2.extend([m1, m2])
    print("2. extend([m1, m2]) →", lst2)

    # 3. append 接收单条消息字典
    lst3 = []
    lst3.append({"role": "user"})
    print("3. append({'role': 'user'}) →", lst3)

    # 4. extend 接收单条消息字典
    lst4 = []
    lst4.extend({"role": "user"})
    print("4. extend({'role': 'user'}) →", lst4)

    # 5. extend 接收字符串 "Hello"
    lst5 = []
    lst5.extend("Hello")
    print("5. extend('Hello') →", lst5)


def example_2():
    """
    a ──────┐
            ├──────► [1, 2, 3]
    b ──────┘
    """
    # Python 中的赋值, 列表是引用类型, 修改 b 会影响 a
    a = [1, 2, 3]
    b = a
    b.append(4)
    print(a)
    print(id(a))
    print(id(b))
    print(a is b)


def example_3():
    """
    浅拷贝示例
    a → 列表对象 (id: 4305822080)
          [0] ──→ 字典D
          [1] ──→ 字典E

    b → 列表对象 (id: 4390083840)
          [0] ──→ 字典D
          [1] ──→ 字典E

    """
    a = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "ok"}]
    b = a.copy()
    print(a == b)
    print(a is b)
    print(id(a))
    print(id(b))
    print(a[0] is b[0])
    print(id(a[0]) == id(b[0]))


def example_4():
    """
    深拷贝示例
    a → 列表对象 (id: 4305822080)
              [0] ──→ 字典D
              [1] ──→ 字典E

    b → 列表对象 (id: 4390083840)
            [0] ──→ 字典F
            [1] ──→ 字典G

    """
    import copy

    a = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "ok"}]
    b = copy.deepcopy(a)
    print(a == b)
    print(a is b)
    print(id(a))
    print(id(b))
    print(a[0] is b[0])
    print(id(a[0]) == id(b[0]))


def example_5():
    """
    Python边界索引示例

    切片 `items[start:stop]`：取 `>= start`、`< stop` 的元素；`stop` 本身不包含。
    """
    items = ["A", "B", "C"]

    # 省略 `start`，默认 start = 0；stop = 0。
    # 从下标 0 开始，到下标 0 之前 → 没有元素。输出：`[]`
    print(items[:0])
    # `-0` 就是 `0`；省略 stop，默认一直切到末尾。等价于 `items[0:]`。
    print(items[-0:])
    # start = 0，不写 stop，一直取到列表最后。
    print(items[0:])
    print((-0) == 0)


def example_6():
    """
    Python 容器真值判断-bool
    空列表、空字典、空字符串等会被视为 False，非空容器会被视为 True。
    """
    print(bool([]))
    print(bool([1]))
    print(bool({}))
    print(bool({"a": 1}))
    print(bool(""))
    print(bool(0))
    print(bool(1))
    print(bool(None))
    print(bool([False]))
    print(bool([None]))
    print(bool([0, 0]))
    print(bool((False,)))
    print(bool({"a": None}))


def example_7():
    """
    Python for 循环示例
        遍历列表中的每个元素，循环结束后，循环变量保留最后一次迭代的值。
    """
    numbers = [10, 20, 30]

    for number in numbers:
        pass

    print(number)


def example_8():
    """
    Python 列表推导式示例
    """
    numbers = [10, 20, 30]
    results = [number for number in numbers]
    print(number)


if __name__ == "__main__":
    # example_1()
    # example_2()
    # example_3()
    # example_4()
    # example_5()
    # example_6()
    example_7()
    example_8()
