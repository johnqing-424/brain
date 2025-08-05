# 私人大脑系统 (Personal Brain System)

基于 **Elasticsearch Graph-RAG + Hybrid Search** 的智能知识管理系统，支持 Obsidian 插件和独立后端服务。

## 🎯 项目特色

- **Graph-RAG**: 基于知识图谱的检索增强生成
- **Hybrid Search**: 向量检索 + BM25 + 图谱元数据融合
- **Agentic LLM**: LangChain 多步推理，支持本地(Ollama)和云端LLM
- **模块化架构**: 独立后端 + 可扩展前端(插件/Web/桌面/移动)
- **隐私优先**: 本地运行，可选云端增强

## 📁 项目结构

```
brain-system/
├── backend/                # FastAPI 后端服务
│   ├── app/
│   │   ├── core/          # 核心模块
│   │   ├── indexer/       # Markdown索引器
│   │   ├── retriever/     # 混合检索引擎
│   │   ├── agent/         # LangChain Agent层
│   │   ├── llm/           # LLM集成
│   │   └── api/           # REST API
│   ├── requirements.txt
│   └── main.py
├── plugin/                # Obsidian 插件
│   ├── src/
│   │   ├── components/    # React组件
│   │   ├── services/      # API服务
│   │   └── main.ts        # 插件入口
│   ├── manifest.json
│   └── package.json
├── examples/              # 使用示例
├── docs/                  # 详细文档
└── docker-compose.yml     # 容器编排
```

## 🚀 快速开始

### 1. 启动后端服务

```bash
cd backend
pip install -r requirements.txt
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 2. 安装 Obsidian 插件

```bash
cd plugin
npm install
npm run build
# 将构建产物复制到 Obsidian 插件目录
```

### 3. 启动 Elasticsearch

```bash
docker-compose up elasticsearch
```

## 🏗️ 系统架构

```
Obsidian Vault → Indexer → Elasticsearch → Agent → LLM → UI
                    ↓         ↓           ↓       ↓
                 解析MD    混合索引    智能推理  多模式输出
```

## 📋 开发路线图

- [x] **Phase 1**: 后端架构 + Obsidian插件
- [ ] **Phase 2**: 独立Web应用 (PWA)
- [ ] **Phase 3**: 桌面/移动客户端
- [ ] **Phase 4**: Coze集成 + 多模态支持

## 📄 License

MIT License - 详见 [LICENSE](LICENSE) 文件
 