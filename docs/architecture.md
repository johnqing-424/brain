# 🏗️ 系统架构设计

本文档详细描述私人大脑系统的技术架构和设计理念。

## 🎯 设计原则

### 1. 模块化架构
- **后端独立**: FastAPI服务可独立部署和扩展
- **前端可替换**: 支持插件、Web、桌面、移动等多种前端
- **组件解耦**: 各模块通过标准接口通信

### 2. 隐私优先
- **本地运行**: 默认使用本地LLM和本地存储
- **数据控制**: 用户完全控制自己的数据
- **可选云端**: 云端LLM作为可选增强

### 3. 可扩展性
- **多LLM支持**: 轻松切换不同的语言模型
- **插件系统**: 支持功能扩展
- **分布式**: 支持集群部署

## 🏛️ 整体架构

```mermaid
graph TB
    subgraph "前端层"
        A[Obsidian插件] --> B[Web应用]
        B --> C[桌面应用]
        C --> D[移动应用]
    end
    
    subgraph "API网关层"
        E[FastAPI Gateway]
    end
    
    subgraph "业务逻辑层"
        F[Agent控制器] --> G[检索引擎]
        G --> H[索引器]
        H --> I[LLM管理器]
    end
    
    subgraph "数据存储层"
        J[Elasticsearch] --> K[Redis缓存]
        K --> L[文件系统]
    end
    
    subgraph "AI服务层"
        M[Ollama本地LLM] --> N[OpenAI]
        N --> O[Anthropic]
    end
    
    A --> E
    E --> F
    I --> M
    G --> J
```

## 🔧 核心组件

### 1. FastAPI 后端服务

```python
# 服务架构
backend/
├── app/
│   ├── core/           # 核心配置和工具
│   │   ├── config.py   # 配置管理
│   │   └── elasticsearch_client.py  # ES客户端
│   ├── indexer/        # 索引器模块
│   │   ├── markdown_parser.py      # Markdown解析
│   │   ├── embeddings.py          # 向量嵌入
│   │   └── indexer.py             # 索引协调器
│   ├── retriever/      # 检索器模块
│   │   └── hybrid_retriever.py    # 混合搜索
│   ├── agent/          # Agent模块
│   │   └── brain_agent.py         # 智能Agent
│   ├── llm/           # LLM集成
│   │   └── providers.py           # LLM提供者
│   └── api/           # API路由
│       └── routes.py              # REST接口
└── main.py            # 应用入口
```

**职责**:
- 提供RESTful API接口
- 协调各模块协作
- 处理认证和权限
- 管理系统状态

### 2. Elasticsearch 存储引擎

```json
{
  "索引设计": {
    "brain_documents": "文档主索引（BM25搜索）",
    "brain_embeddings": "向量嵌入索引（语义搜索）", 
    "brain_graph": "图谱关系索引",
    "brain_metadata": "元数据索引"
  }
}
```

**特性**:
- **混合搜索**: BM25 + 向量相似性 + 图谱关系
- **实时索引**: 支持增量更新
- **分布式**: 支持集群扩展
- **全文搜索**: 支持复杂查询语法

### 3. Graph-RAG 引擎

```python
# Graph-RAG 工作流
def graph_rag_pipeline(query: str):
    # 1. 多路检索
    bm25_results = bm25_search(query)
    vector_results = vector_search(query) 
    graph_results = graph_search(query)
    
    # 2. 结果融合
    merged_results = hybrid_fusion(
        bm25_results, vector_results, graph_results
    )
    
    # 3. 上下文构建
    context = build_context(merged_results)
    
    # 4. LLM生成
    answer = llm_generate(query, context)
    
    return answer, sources, reasoning
```

**优势**:
- **多维检索**: 关键词+语义+关系三重保障
- **上下文丰富**: 利用图谱关系提供更全面的上下文
- **可解释性**: 提供检索路径和推理过程

### 4. Agent 决策系统

```python
# Agent 工作流程
class BrainAgent:
    def process_query(self, query: str):
        # 1. 意图识别
        intent = self.analyze_intent(query)
        
        # 2. 策略选择
        strategy = self.select_strategy(intent)
        
        # 3. 工具调用
        tools = self.get_tools(strategy)
        results = self.execute_tools(tools, query)
        
        # 4. 结果整合
        answer = self.synthesize_answer(results)
        
        return answer
```

**能力**:
- **多步推理**: 复杂问题分解执行
- **工具调用**: 动态选择和组合工具
- **自适应**: 根据任务调整策略
- **可扩展**: 易于添加新工具和策略

## 🔀 数据流设计

### 1. 索引流程

```mermaid
sequenceDiagram
    participant U as User
    participant P as Plugin
    participant A as API
    participant I as Indexer
    participant E as Embeddings
    participant ES as Elasticsearch
    
    U->>P: 保存笔记
    P->>A: POST /index/file
    A->>I: 解析Markdown
    I->>I: 提取元数据
    I->>E: 生成向量
    E->>I: 返回嵌入
    I->>ES: 批量写入
    ES->>A: 索引完成
    A->>P: 响应结果
```

### 2. 查询流程

```mermaid
sequenceDiagram
    participant U as User
    participant P as Plugin
    participant A as API
    participant AG as Agent
    participant R as Retriever
    participant ES as Elasticsearch
    participant L as LLM
    
    U->>P: 提问
    P->>A: POST /query
    A->>AG: 处理查询
    AG->>R: 混合搜索
    R->>ES: 多路检索
    ES->>R: 返回结果
    R->>AG: 融合排序
    AG->>L: 生成回答
    L->>AG: 返回答案
    AG->>A: 完整响应
    A->>P: 流式返回
```

## 🎨 前端架构

### 1. Obsidian 插件

```typescript
// 插件架构
plugin/
├── src/
│   ├── main.ts          # 插件入口
│   ├── types/           # 类型定义
│   ├── services/        # API服务
│   ├── views/           # 视图组件
│   ├── components/      # React组件
│   ├── settings/        # 设置面板
│   └── ui/             # UI工具
├── manifest.json        # 插件清单
└── package.json        # 依赖配置
```

**特性**:
- **React集成**: 现代化UI组件
- **TypeScript**: 类型安全
- **API抽象**: 统一的后端接口
- **状态管理**: 本地状态和缓存

### 2. Web 应用（未来）

```typescript
// Web应用架构
web/
├── src/
│   ├── pages/          # 页面组件
│   ├── components/     # 共享组件
│   ├── services/       # API服务
│   ├── store/         # 状态管理
│   └── utils/         # 工具函数
├── public/            # 静态资源
└── package.json       # 依赖配置
```

## 🔐 安全架构

### 1. 数据安全
- **本地优先**: 数据默认存储在本地
- **加密传输**: HTTPS/TLS加密
- **访问控制**: JWT认证和授权
- **数据脱敏**: 敏感信息处理

### 2. API安全
```python
# 安全中间件
@app.middleware("http")
async def security_middleware(request: Request, call_next):
    # 1. 身份验证
    user = await authenticate(request)
    
    # 2. 权限检查
    if not authorize(user, request.url.path):
        raise HTTPException(401)
    
    # 3. 限流保护
    if not rate_limit_check(user):
        raise HTTPException(429)
    
    response = await call_next(request)
    return response
```

### 3. 隐私保护
- **数据最小化**: 只收集必要数据
- **用户控制**: 用户完全控制数据
- **透明性**: 开源可审计
- **合规性**: 遵循GDPR等法规

## ⚡ 性能优化

### 1. 缓存策略

```python
# 多层缓存
class CacheManager:
    def __init__(self):
        self.memory_cache = LRUCache(1000)  # 内存缓存
        self.redis_cache = RedisCache()     # 分布式缓存
        self.disk_cache = DiskCache()       # 磁盘缓存
    
    async def get(self, key: str):
        # L1: 内存缓存
        if value := self.memory_cache.get(key):
            return value
        
        # L2: Redis缓存
        if value := await self.redis_cache.get(key):
            self.memory_cache.set(key, value)
            return value
        
        # L3: 磁盘缓存
        if value := await self.disk_cache.get(key):
            await self.redis_cache.set(key, value)
            self.memory_cache.set(key, value)
            return value
        
        return None
```

### 2. 并发处理

```python
# 异步并发
async def parallel_search(query: str):
    tasks = [
        asyncio.create_task(bm25_search(query)),
        asyncio.create_task(vector_search(query)),
        asyncio.create_task(graph_search(query))
    ]
    
    results = await asyncio.gather(*tasks)
    return merge_results(results)
```

### 3. 资源优化

```yaml
# Docker资源限制
version: '3.8'
services:
  brain-backend:
    deploy:
      resources:
        limits:
          cpus: '2.0'
          memory: 4G
        reservations:
          cpus: '1.0'
          memory: 2G
```

## 🔄 扩展架构

### 1. 微服务演进

```mermaid
graph LR
    subgraph "单体架构(v1.0)"
        A[FastAPI单体]
    end
    
    subgraph "微服务架构(v2.0)"
        B[API Gateway] --> C[索引服务]
        B --> D[搜索服务]
        B --> E[AI服务]
        B --> F[用户服务]
    end
    
    subgraph "容器化部署"
        G[Kubernetes] --> H[服务网格]
        H --> I[负载均衡]
        I --> J[自动扩缩容]
    end
```

### 2. 插件生态

```typescript
// 插件接口
interface BrainPlugin {
    name: string;
    version: string;
    
    // 生命周期
    onLoad(): Promise<void>;
    onUnload(): Promise<void>;
    
    // 功能扩展
    registerTools?(): Tool[];
    registerRoutes?(): Route[];
    registerComponents?(): Component[];
}
```

### 3. 多模态支持

```python
# 多模态架构
class MultiModalProcessor:
    def __init__(self):
        self.text_processor = TextProcessor()
        self.image_processor = ImageProcessor()  # 未来
        self.audio_processor = AudioProcessor()  # 未来
        self.video_processor = VideoProcessor()  # 未来
    
    async def process(self, content: Any):
        if isinstance(content, str):
            return await self.text_processor.process(content)
        elif isinstance(content, Image):
            return await self.image_processor.process(content)
        # ...
```

## 📊 监控和运维

### 1. 健康检查

```python
# 健康检查端点
@app.get("/health")
async def health_check():
    checks = {
        "api": True,
        "elasticsearch": await es_client.ping(),
        "redis": await redis_client.ping(),
        "llm": await llm_client.health_check()
    }
    
    status = "healthy" if all(checks.values()) else "unhealthy"
    return {"status": status, "checks": checks}
```

### 2. 指标收集

```python
# Prometheus指标
from prometheus_client import Counter, Histogram, Gauge

# 请求计数
REQUEST_COUNT = Counter('brain_requests_total', 'Total requests', ['method', 'endpoint'])

# 响应时间
REQUEST_DURATION = Histogram('brain_request_duration_seconds', 'Request duration')

# 系统指标
ELASTICSEARCH_DOCS = Gauge('brain_elasticsearch_docs', 'Document count')
ACTIVE_USERS = Gauge('brain_active_users', 'Active users')
```

### 3. 日志系统

```python
# 结构化日志
import structlog

logger = structlog.get_logger()

@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    start_time = time.time()
    
    logger.info(
        "request_start",
        method=request.method,
        url=str(request.url),
        user_id=getattr(request.state, 'user_id', None)
    )
    
    response = await call_next(request)
    
    logger.info(
        "request_end",
        method=request.method,
        url=str(request.url),
        status_code=response.status_code,
        duration=time.time() - start_time
    )
    
    return response
```

通过这种架构设计，私人大脑系统既保证了功能的完整性和性能，又具备了良好的可扩展性和可维护性，能够满足从个人使用到企业级部署的各种需求。