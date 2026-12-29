# Mermaid 基础语法速查

>Mermaid 是一种用 Markdown 代码块生成图表的文本语法。
常用图表：流程图、时序图、类图、状态图、甘特图、饼图等。

## 1. 基本使用方式

在 Markdown 中使用 `mermaid` 代码块：

````markdown
```mermaid
flowchart LR
    A[开始] --> B[处理]
    B --> C[结束]
```
````

渲染结果：

```
flowchart LR
    A[开始] --> B[处理]
    B --> C[结束]
```

***

## 2. 流程图

### 2.1 声明方向

```
flowchart LR
    A[开始] --> B[结束]
```

| 写法             | 方向               |
| -------------- | ---------------- |
| `flowchart TB` | 从上到下             |
| `flowchart TD` | 从上到下，和 `TB` 基本一致 |
| `flowchart BT` | 从下到上             |
| `flowchart LR` | 从左到右             |
| `flowchart RL` | 从右到左             |

<!--editor-kit-table-meta=%7B%22version%22%3A1%2C%22cells%22%3A%5B%7B%22row%22%3A2%2C%22col%22%3A1%2C%22ops%22%3A%5B%7B%22insert%22%3A%22*%22%2C%22attributes%22%3A%7B%22lmkr%22%3A%221%22%7D%7D%2C%7B%22insert%22%3A%22%E4%BB%8E%E4%B8%8A%E5%88%B0%E4%B8%8B%EF%BC%8C%E5%92%8C%20%22%2C%22attributes%22%3A%7B%7D%7D%2C%7B%22insert%22%3A%22TB%22%2C%22attributes%22%3A%7B%22inlineCode%22%3A%22true%22%7D%7D%2C%7B%22insert%22%3A%22%20%E5%9F%BA%E6%9C%AC%E4%B8%80%E8%87%B4%5Cn%22%2C%22attributes%22%3A%7B%7D%7D%5D%7D%5D%7D-->

### 2.2 节点形状

```
flowchart LR
    A[矩形]
    B(圆角矩形)
    C((圆形))
    D{菱形判断}
    E>平行四边形]
    F{{六边形}}
    G[/数据库/]
```

| 语法 | 形状 |
| --- | --- |
| `A[文本]` | 矩形 |
| `A(文本)` | 圆角矩形 |
| `A((文本))` | 圆形 |
| `A{文本}` | 菱形判断框 |
| `A>文本]` | 平行四边形 |
| `A{{文本}}` | 六边形 |
| `A[/文本/]` | 数据库/圆柱体 |
| `A[/文本\]` | 文档形状 |

### 2.3 节点文字

普通文字：

```
flowchart LR
    A[读取数据]
```

包含特殊字符时，建议使用双引号：

```
flowchart LR
    A["读取文件：data.json"]
```

可以使用 `<br/>` 换行：

```
flowchart LR
    A["第一行<br/>第二行"]
```

### 2.4 连线

```
flowchart LR
    A --> B
    A --- B
    A -- 说明 --> B
    A -.-> B
    A ==> B
    A == 说明 ==> B
```

| 语法              | 含义       |
| --------------- | -------- |
| `A --> B`       | 带箭头的实线   |
| `A --- B`       | 不带箭头的实线  |
| `A -- 说明 --> B` | 带文字的实线箭头 |
| `A -.-> B`      | 虚线箭头     |
| `A -. 说明 .-> B` | 带文字的虚线箭头 |
| `A ==> B`       | 粗箭头      |
| `A == 说明 ==> B` | 带文字的粗箭头  |

### 2.5 条件分支

```
flowchart TD
    A[开始] --> B{是否成功?}
    B -->|是| C[继续执行]
    B -->|否| D[重试]
    D --> B
```

### 2.6 子图

```
flowchart TD
    subgraph 输入阶段
        A[读取数据] --> B[校验数据]
    end

    subgraph 处理阶段
        C[分析数据] --> D[生成结果]
    end

    B --> C
```

子图也可以设置方向：

```
flowchart TD
    subgraph 输入阶段
        direction LR
        A[读取] --> B[校验]
    end
```

### 2.7 节点样式

定义样式：

```
flowchart LR
    A[成功] --> B[结束]

    classDef success fill:#d4edda,stroke:#28a745,color:#155724
    class A success
```

直接给节点添加样式类：

```
flowchart LR
    A[成功]:::success --> B[结束]

    classDef success fill:#d4edda,stroke:#28a745,color:#155724
```

常用样式属性：

| 属性 | 作用 |
| --- | --- |
| `fill` | 背景色 |
| `stroke` | 边框颜色 |
| `stroke-width` | 边框宽度 |
| `color` | 文字颜色 |
| `font-size` | 字体大小 |
| `rx` | 圆角大小 |
| `ry` | 圆角大小 |

### 2.8 简单流程图模板

```
flowchart TD
    A[开始] --> B[获取输入]
    B --> C{参数是否合法?}
    C -->|是| D[执行业务逻辑]
    C -->|否| E[返回参数错误]
    D --> F{执行是否成功?}
    F -->|是| G[返回成功结果]
    F -->|否| H[记录错误并重试]
    H --> D
    G --> I[结束]
    E --> I
```

***

## 3. 时序图

```
sequenceDiagram
    participant 用户
    participant 前端
    participant 后端
    participant 数据库

    用户->>前端: 提交请求
    前端->>后端: 调用接口
    后端->>数据库: 查询数据
    数据库-->>后端: 返回数据
    后端-->>前端: 返回响应
    前端-->>用户: 展示结果
```

### 3.1 常用箭头

| 语法 | 含义 |
| --- | --- |
| `A->>B` | 实线箭头 |
| `A-->>B` | 虚线箭头，通常表示返回 |
| `A->B` | 实线无箭头 |
| `A-->B` | 虚线无箭头 |
| `A-xB` | 带叉的实线箭头 |
| `A--xB` | 带叉的虚线箭头 |

### 3.2 消息文字

```
sequenceDiagram
    A->>B: 发送消息
```

### 3.3 备注

```
sequenceDiagram
    A->>B: 请求
    Note over A,B: 这里表示等待响应
    B-->>A: 响应
```

### 3.4 循环和条件

```
sequenceDiagram
    participant A
    participant B

    loop 最多重试 3 次
        A->>B: 请求
        alt 成功
            B-->>A: 返回结果
        else 失败
            B-->>A: 返回错误
        end
    end
```

### 3.5 激活状态

```
sequenceDiagram
    A->>B: 请求
    activate B
    B->>C: 查询
    C-->>B: 数据
    B-->>A: 响应
    deactivate B
```

也可以简写：

```
sequenceDiagram
    A->>+B: 请求
    B-->>-A: 响应
```

***

## 4. 类图

```
classDiagram
    class Animal {
        +String name
        +int age
        +eat() void
        +sleep() void
    }

    class Dog {
        +String breed
        +bark() void
    }

    Animal <|-- Dog
```

### 4.1 类成员

```
classDiagram
    class User {
        +String id
        -String password
        +login() bool
        +logout() void
    }
```

| 符号 | 可见性 |
| --- | --- |
| `+` | public |
| `-` | private |
| `#` | protected |
| `~` | package/internal |

### 4.2 关系

| 语法 | 关系 |
| --- | --- |
| \`A < | -- B\` |
| \`A < | .. B\` |
| `A *-- B` | 组合 |
| `A o-- B` | 聚合 |
| `A --> B` | 关联 |
| `A ..> B` | 依赖 |
| \`A .. | > B\` |

示例：

```
classDiagram
    class Order
    class OrderItem
    class User

    User "1" --> "*" Order : 拥有
    Order "1" *-- "*" OrderItem : 包含
```

***

## 5. 状态图

```
stateDiagram-v2
    [*] --> 待处理
    待处理 --> 处理中: 开始处理
    处理中 --> 成功: 处理完成
    处理中 --> 失败: 发生异常
    失败 --> 待处理: 重试
    成功 --> [*]
```

### 5.1 状态说明

```
stateDiagram-v2
    [*] --> 空闲
    空闲 --> 运行中: start
    运行中 --> 空闲: stop
```

`[*]` 表示起点或终点。

### 5.2 复合状态

```
stateDiagram-v2
    [*] --> 订单处理

    state 订单处理 {
        [*] --> 待支付
        待支付 --> 已支付: 支付成功
        已支付 --> 已发货: 发货
    }

    订单处理 --> 已完成: 确认收货
```

***

## 6. 甘特图

```
gantt
    title 项目排期
    dateFormat YYYY-MM-DD
    axisFormat %m-%d

    section 需求阶段
    需求分析 :a1, 2026-12-01, 3d
    需求评审 :after a1, 2d

    section 开发阶段
    后端开发 :a2, 2026-12-06, 5d
    前端开发 :after a1, 5d

    section 测试阶段
    联调测试 :after a2, 3d
```

常用配置：

```
gantt
    title 项目排期
    dateFormat YYYY-MM-DD
    axisFormat %Y-%m-%d
```

***

## 7. 饼图

```
pie title 任务分布
    "开发" : 45
    "测试" : 25
    "文档" : 15
    "沟通" : 15
```

***

## 8. 思维导图

```
mindmap
  root((Mermaid))
    流程图
      节点
      连线
      子图
    时序图
      参与者
      消息
      激活状态
    类图
      属性
      方法
      关系
    状态图
      状态
      转换
```

注意：思维导图的层级使用缩进表示。

***

## 9. 常见错误排查

### 9.1 节点文字中有特殊字符

错误：

```
flowchart LR
    A[用户: 登录/注册]
```

建议：

```
flowchart LR
    A["用户: 登录/注册"]
```

### 9.2 节点 ID 使用中文

不推荐：

```
flowchart LR
    开始[开始]
```

推荐：

```
flowchart LR
    start[开始]
```

### 9.3 箭头文字中的特殊字符

如果连线文字包含括号、冒号等，建议加引号：

```
flowchart LR
    A -- "成功: 200" --> B
```

### 9.4 图表没有渲染

检查：

1. 代码块是否使用 ```` ```mermaid ````。
2. 图表类型是否拼写正确，例如 `flowchart`、`sequenceDiagram`。
3. 节点 ID 是否重复。
4. 括号、引号、方括号是否配对。
5. 渲染工具是否支持 Mermaid。

***

## 10. 高频模板速查

### 10.1 基础流程

```
flowchart TD
    A[开始] --> B[处理]
    B --> C[结束]
```

### 10.2 判断分支

```
flowchart TD
    A[开始] --> B{判断}
    B -->|是| C[执行]
    B -->|否| D[返回]
```

### 10.3 子图分组

```
flowchart TD
    subgraph 输入
        A[读取] --> B[校验]
    end

    subgraph 输出
        C[处理] --> D[保存]
    end

    B --> C
```

### 10.4 时序图

```
sequenceDiagram
    participant A
    participant B

    A->>B: 请求
    B-->>A: 响应
```

### 10.5 类图

```
classDiagram
    class A {
        +String name
        +doSomething() void
    }

    class B {
        +String title
    }

    A <|-- B
```

### 10.6 状态图

```
stateDiagram-v2
    [*] --> 待处理
    待处理 --> 处理中: 开始
    处理中 --> 成功: 完成
    处理中 --> 失败: 异常
    失败 --> 待处理: 重试
    成功 --> [*]
```

***

## 11. 记忆口诀

- `flowchart`：流程图，`LR` 横向，`TD` 纵向。
- `sequenceDiagram`：时序图，`->>` 请求，`-->>` 返回。
- `classDiagram`：类图，`+` 公开，`-` 私有。
- `stateDiagram-v2`：状态图，`[*]` 表示起点或终点。
- `subgraph`：分组。
- `classDef`：定义样式。
- 特殊文字优先加双引号。