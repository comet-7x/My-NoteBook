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


根据两位同学的思路完善后的流程
@词不达意: 加es，pageindex多路召回，短期记忆（最近几轮)，用户画像，对话记忆存milvus

@小哇哇: faq＋Redis以及知识沉淀，后期只维护faq，主要还是根据业务，优化得从链路优化，索引的构建库的选型等等
```mermaid
flowchart TD
    %% ================= 离线索引与治理层 =================
    subgraph Offline ["离线索引与知识沉淀底座"]
        RawDoc["原始文档 (PDF/Word/Wiki)"] --> DocSplit{"文档特征分流"}
        DocSplit -->|"常规文档/碎片知识"| CtxChunk["语义分块 + Contextual 摘要注入"]
        DocSplit -->|"长篇结构化文档<br/>(合同/年报/手册)"| TreeBuild["PageIndex 目录树构建<br/>(章节结构 + 节点摘要)"]

        CtxChunk --> MilvusKB[("Milvus 知识库<br/>Dense + 原生BM25 + Scalar<br/>(可选外挂 ES 承接强词法检索)")]
        CtxChunk --> DocStore[("父文档与血缘库<br/>MySQL / S3")]
        TreeBuild --> PageIdxStore[("PageIndex 树索引存储")]

        FAQDB[("黄金 FAQ 库<br/>(绑定 source_doc_id 血缘)")]
        RawDoc -.->|"文档变更触发血缘失效"| FAQDB
    end

    %% ================= 记忆管理子系统 =================
    subgraph Memory ["三层记忆子系统 (按 user_id 严格隔离)"]
        ShortMem[("短期记忆<br/>Redis 最近N轮 + 滚动摘要")]
        UserProfile[("用户画像<br/>角色/权限/偏好")]
        LongMem[("长期对话记忆<br/>Milvus 独立Collection<br/>(异步提炼关键事实+时间衰减)")]
    end

    %% ================= 在线主链路 =================
    subgraph S1 ["阶段 1：上下文理解与输入护栏"]
        UserQ(["用户提问"]) --> GuardIn["输入护栏 + 加载短期记忆/画像"]
        ShortMem -.-> GuardIn
        UserProfile -.-> GuardIn
        GuardIn --> Coref["多轮指代消解 → 独立语义 Query"]
    end

    subgraph S2 ["阶段 2：黄金 FAQ 与分层语义缓存"]
        Coref --> L1{"L1 Redis 精确缓存<br/>(Query Hash + 权限版本)"}
        L1 -->|"命中"| FastOut["极速返回"]
        L1 -->|"未命中"| L2{"L2 Redis 语义缓存 / 黄金 FAQ<br/>(cosine > 0.92 + 权限匹配)"}
        FAQDB -.->|"同步预热"| L2
        L2 -->|"命中"| FastOut
        L2 -->|"未命中"| Planner
    end

    subgraph S3 ["阶段 3：合一路由与检索规划 (单次轻量 LLM)"]
        Planner["Unified Query Planner (Structured Output)<br/>输出：意图 / 检索模式 / 改写Query / 过滤条件 / 是否查长期记忆"]
        Planner --> Route{"路由分发"}
        Route -->|"闲聊/通用"| DirectLLM["通用 LLM 直接回复"]
        Route -->|"意图模糊"| Clarify["反问澄清"]
        Route -->|"专业知识检索"| RecallPlan["并发召回调度"]
    end

    subgraph S4 ["阶段 4：分级多路召回与按需深度下钻"]
        RecallPlan --> WideRecall["广度召回：Metadata预过滤 + 并发混合检索<br/>(Milvus Dense+BM25 / 可选 ES) + RRF融合"]
        MilvusKB -.-> WideRecall

        RecallPlan -.->|"需历史背景时触发"| MemRecall["按 user_id 召回长期对话记忆"]
        LongMem -.-> MemRecall

        WideRecall --> NeedDeep{"命中长文档且需<br/>跨章节/图表精确推理?"}
        NeedDeep -->|"否 (常规路径)"| Rerank
        NeedDeep -->|"是 (二阶段下钻)"| PageDeep["PageIndex 树推理检索<br/>(仅针对候选 Top-N 长文档)"]
        PageIdxStore -.-> PageDeep
        PageDeep --> Rerank
    end

    subgraph S5 ["阶段 5：精排、CRAG 门控与溯源生成"]
        Rerank["子块精排<br/>(Qwen3-Reranker / BGE-v2-M3)"] --> CRAG{"CRAG 置信度门控"}
        CRAG -->|"证据不足"| Fallback["放宽过滤重写 / 外部工具检索 / 诚实拒答"]
        CRAG -->|"通过"| ParentAgg["映射父文档去重 + Token 预算动态装填"]
        DocStore -.-> ParentAgg

        ParentAgg --> GenPrompt["组装 Context([S1],[S2]) + 画像 + 记忆"]
        MemRecall -.-> GenPrompt
        GenPrompt --> MainLLM["主 LLM 流式生成"]
        MainLLM --> GroundCheck{"忠实度 / 幻觉护栏"}
        GroundCheck -->|"通过"| FinalOut(["返回带溯源答案"])
        GroundCheck -->|"编造风险"| Revise["约束重写/降级"] --> FinalOut
    end

    %% ================= 异步飞轮与记忆沉淀 =================
    subgraph Flywheel ["异步闭环：记忆提炼 + 知识沉淀飞轮"]
        FinalOut -.->|"异步写回"| MemExtractor["异步提炼：更新短期摘要 / 画像 / 长期事实"]
        MemExtractor -.-> ShortMem
        MemExtractor -.-> UserProfile
        MemExtractor -.-> LongMem

        FinalOut -.->|"埋点与反馈"| AuditQueue["高频问答 / Badcase 聚类挖掘"]
        Fallback -.->|"缺口上报"| AuditQueue
        AuditQueue --> HITL["LLM 生成标准 Q&A 草案 → 运营审核"]
        HITL -->|"审核通过"| FAQDB
    end

    FastOut --> FinalOut
    DirectLLM --> FinalOut
    Clarify --> FinalOut
    Fallback --> FinalOut
```