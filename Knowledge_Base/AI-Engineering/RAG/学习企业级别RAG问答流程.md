初步的思路
```mermaid
flowchart TD
    subgraph L1 ["环节 1：用户提问"]
        Start(["开始 (用户提问)"])
    end

    subgraph L2 ["环节 2：精确缓存判断"]
        RedisDirect{"判断Redis是否能直接命中"}
        DirectRet1["直接返回答案"]
    end

    subgraph L3 ["环节 3：BM25 检索与二级缓存"]
        BM25{"BM25 (关键字检索)"}
        RedisAns{"Redis是否有答案"}
        DirectRet2["直接返回答案"]
    end

    subgraph L4 ["环节 4：数据库兜底与回写"]
        MySQL["MySQL获取答案并返回"]
    end

    subgraph L5 ["环节 5：意图识别与分流"]
        Intent["意图识别<br/>(Bert微调模型分类)"]
        IntentDec{"通用问题 / 专业问题"}
        GenPrompt["用户完整提示词 + 历史对话记录"]
        GenLLM["LLM"]
    end

    subgraph L6 ["环节 6：检索策略路由"]
        Router["策略选择器<br/>(调用大模型接口判断)"]
    end

    subgraph L7 ["环节 7：查询改写与检索分支"]
        S_Direct["直接检索"]
        S_HyDE["假设问题检索<br/>(生成假设问题)"]
        S_Sub["子问题检索<br/>(问题拆分)"]
        S_StepBack["回溯问题检索<br/>(简化问题)"]
    end

    subgraph L8 ["环节 8：混合检索与粗排"]
        BGEM3["BGE-M3向量化后，混合检索"]
        Sparse["稀疏向量"]
        Dense["稠密向量"]
        Milvus[("Milvus")]
        CoarseRank["粗排召回的文档<br/>ranker (相似度)"]
    end

    subgraph L9 ["环节 9：去重、精排与生成"]
        ParentDedup["父文档去重"]
        Reranker["BGE-Reranker-Large<br/>精排 (语义理解)"]
        Top3["取得分排名top3的文档返回给LLM"]
        FinalPrompt["用户完整提示词 + 历史对话记录"]
        EndNode(["结束 (返回答案)"])
    end

    %% 环节 1 -> 2
    Start --> RedisDirect
    RedisDirect -->|"是"| DirectRet1
    DirectRet1 --> EndNode
    RedisDirect -->|"否"| BM25

    %% 环节 3 -> 4 / 5
    BM25 -->|"检索到相关分词<br/>score > 0.9"| RedisAns
    RedisAns -->|"是"| DirectRet2
    DirectRet2 --> EndNode
    RedisAns -->|"否"| MySQL
    MySQL --> EndNode
    MySQL -.->|"返回并同步更新到Redis"| RedisAns
    BM25 -->|"score < 0.9阈值"| Intent

    %% 环节 5 -> 6
    Intent --> IntentDec
    IntentDec -->|"通用"| GenPrompt
    GenPrompt --> GenLLM
    GenLLM --> EndNode
    IntentDec -->|"专业问题"| Router

    %% 环节 6 -> 7
    Router --> S_Direct
    Router -->|"问题改写"| S_HyDE
    Router -->|"问题改写"| S_Sub
    Router -->|"问题改写"| S_StepBack

    %% 环节 7 -> 8
    S_Direct --> BGEM3
    S_HyDE --> BGEM3
    S_Sub --> BGEM3
    S_StepBack --> BGEM3

    BGEM3 --> Sparse
    BGEM3 --> Dense
    Sparse --> Milvus
    Dense --> Milvus
    Milvus -->|"双路召回"| CoarseRank

    %% 环节 8 -> 9
    CoarseRank --> ParentDedup
    ParentDedup --> Reranker
    Reranker --> Top3
    Top3 --> FinalPrompt
    FinalPrompt --> EndNode
```


Gemini Neon给出的优化思路：
```mermaid
flowchart TD
    subgraph L1 ["环节 1：用户提问"]
        Start(["开始 (用户提问)"])
    end

    subgraph L2 ["环节 2：精确缓存判断"]
        RedisDirect{"判断Redis是否能直接命中"}
        DirectRet1["直接返回答案"]
    end

    subgraph L3 ["环节 3：BM25 检索与二级缓存"]
        BM25{"BM25 (关键字检索)"}
        RedisAns{"Redis是否有答案"}
        DirectRet2["直接返回答案"]
    end

    subgraph L4 ["环节 4：数据库兜底与回写"]
        MySQL["MySQL获取答案并返回"]
    end

    subgraph L5 ["环节 5：意图识别与分流"]
        Intent["意图识别<br/>(Bert微调模型分类)"]
        IntentDec{"通用问题 / 专业问题"}
        GenPrompt["用户完整提示词 + 历史对话记录"]
        GenLLM["LLM"]
    end

    subgraph L6 ["环节 6：检索策略路由"]
        Router["策略选择器<br/>(调用大模型接口判断)"]
    end

    subgraph L7 ["环节 7：查询改写与检索分支"]
        S_Direct["直接检索"]
        S_HyDE["假设问题检索<br/>(生成假设问题)"]
        S_Sub["子问题检索<br/>(问题拆分)"]
        S_StepBack["回溯问题检索<br/>(简化问题)"]
    end

    subgraph L8 ["环节 8：混合检索与粗排"]
        BGEM3["BGE-M3向量化后，混合检索"]
        Sparse["稀疏向量"]
        Dense["稠密向量"]
        Milvus[("Milvus")]
        CoarseRank["粗排召回的文档<br/>ranker (相似度)"]
    end

    subgraph L9 ["环节 9：去重、精排与生成"]
        ParentDedup["父文档去重"]
        Reranker["BGE-Reranker-Large<br/>精排 (语义理解)"]
        Top3["取得分排名top3的文档返回给LLM"]
        FinalPrompt["用户完整提示词 + 历史对话记录"]
        EndNode(["结束 (返回答案)"])
    end

    %% 环节 1 -> 2
    Start --> RedisDirect
    RedisDirect -->|"是"| DirectRet1
    DirectRet1 --> EndNode
    RedisDirect -->|"否"| BM25

    %% 环节 3 -> 4 / 5
    BM25 -->|"检索到相关分词<br/>score > 0.9"| RedisAns
    RedisAns -->|"是"| DirectRet2
    DirectRet2 --> EndNode
    RedisAns -->|"否"| MySQL
    MySQL --> EndNode
    MySQL -.->|"返回并同步更新到Redis"| RedisAns
    BM25 -->|"score < 0.9阈值"| Intent

    %% 环节 5 -> 6
    Intent --> IntentDec
    IntentDec -->|"通用"| GenPrompt
    GenPrompt --> GenLLM
    GenLLM --> EndNode
    IntentDec -->|"专业问题"| Router

    %% 环节 6 -> 7
    Router --> S_Direct
    Router -->|"问题改写"| S_HyDE
    Router -->|"问题改写"| S_Sub
    Router -->|"问题改写"| S_StepBack

    %% 环节 7 -> 8
    S_Direct --> BGEM3
    S_HyDE --> BGEM3
    S_Sub --> BGEM3
    S_StepBack --> BGEM3

    BGEM3 --> Sparse
    BGEM3 --> Dense
    Sparse --> Milvus
    Dense --> Milvus
    Milvus -->|"双路召回"| CoarseRank

    %% 环节 8 -> 9
    CoarseRank --> ParentDedup
    ParentDedup --> Reranker
    Reranker --> Top3
    Top3 --> FinalPrompt
    FinalPrompt --> EndNode
```