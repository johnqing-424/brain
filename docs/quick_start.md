# 🚀 快速开始指南

本指南将帮助您快速部署和使用私人大脑系统。

## 📋 系统要求

### 最小要求
- **操作系统**: Linux/macOS/Windows
- **内存**: 4GB RAM
- **存储**: 10GB 可用空间
- **Python**: 3.8+
- **Node.js**: 16+

### 推荐配置
- **内存**: 8GB+ RAM
- **存储**: 20GB+ SSD
- **GPU**: NVIDIA GPU (支持CUDA，用于本地LLM加速)

## 🐳 Docker 快速部署（推荐）

### 1. 克隆项目
```bash
git clone https://github.com/your-org/brain-system.git
cd brain-system
```

### 2. 配置环境变量
```bash
cp backend/.env.example backend/.env
# 编辑 .env 文件，配置您的 API 密钥
```

### 3. 启动服务
```bash
# 启动所有服务
docker-compose up -d

# 查看服务状态
docker-compose ps

# 查看日志
docker-compose logs -f
```

### 4. 验证部署
```bash
# 检查后端API
curl http://localhost:8000/health

# 检查Elasticsearch
curl http://localhost:9200/_cluster/health
```

## 🔧 手动部署

### 1. 后端服务

```bash
cd backend

# 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 编辑 .env 文件

# 启动后端
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 2. Elasticsearch

```bash
# 使用 Docker 启动 Elasticsearch
docker run -d \
  --name brain-elasticsearch \
  -p 9200:9200 -p 9300:9300 \
  -e "discovery.type=single-node" \
  -e "xpack.security.enabled=false" \
  docker.elastic.co/elasticsearch/elasticsearch:8.11.0
```

### 3. Ollama（本地LLM）

```bash
# 安装 Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# 启动服务
ollama serve

# 下载模型
ollama pull qwen2.5:7b
ollama pull nomic-embed-text
```

### 4. Obsidian 插件

```bash
cd plugin

# 安装依赖
npm install

# 构建插件
npm run build

# 复制到 Obsidian 插件目录
cp -r dist/* ~/.obsidian/plugins/brain-system/
```

## ⚙️ 配置指南

### 1. 后端配置

编辑 `backend/.env` 文件：

```env
# 基础配置
APP_NAME="私人大脑系统"
DEBUG=true
HOST="0.0.0.0"
PORT=8000

# Elasticsearch
ELASTICSEARCH_URL="http://localhost:9200"

# 选择 LLM 提供者
DEFAULT_LLM_PROVIDER="ollama"  # ollama | openai | anthropic

# Ollama 配置
OLLAMA_URL="http://localhost:11434"
OLLAMA_MODEL="qwen2.5:7b"

# 如果使用 OpenAI
OPENAI_API_KEY="your-api-key"
OPENAI_MODEL="gpt-4"

# 如果使用 Anthropic
ANTHROPIC_API_KEY="your-api-key"
ANTHROPIC_MODEL="claude-3-sonnet-20240229"
```

### 2. 插件配置

在 Obsidian 中：
1. 打开 设置 → 第三方插件
2. 启用"私人大脑系统"插件
3. 配置后端服务地址：`http://localhost:8000`
4. 选择LLM提供者和模型

## 📚 首次使用

### 1. 索引您的知识库

```bash
# 使用 API 索引
curl -X POST "http://localhost:8000/api/v1/index" \
  -H "Content-Type: application/json" \
  -d '{"vault_path": "/path/to/your/obsidian/vault", "force_reindex": false}'
```

或在 Obsidian 中：
1. 按 `Ctrl+P` 打开命令面板
2. 搜索"重新索引知识库"
3. 执行命令

### 2. 测试AI对话

```bash
# API 测试
curl -X POST "http://localhost:8000/api/v1/query" \
  -H "Content-Type: application/json" \
  -d '{"question": "什么是机器学习？", "max_tokens": 500}'
```

或在 Obsidian 中：
1. 按 `Ctrl+P` 打开命令面板
2. 搜索"打开AI助手聊天"
3. 开始对话

### 3. 搜索测试

```bash
# 搜索测试
curl -X POST "http://localhost:8000/api/v1/search" \
  -H "Content-Type: application/json" \
  -d '{"query": "机器学习", "size": 10}'
```

## 🔍 功能概览

### 核心功能

1. **AI对话**: 基于知识库的智能问答
2. **混合搜索**: BM25 + 向量 + 图谱的融合搜索
3. **智能链接**: 自动推荐相关笔记链接
4. **内容摘要**: AI生成笔记摘要
5. **图谱分析**: 知识关系可视化

### 命令快捷键

| 功能 | 快捷键 | 命令 |
|------|--------|------|
| 打开AI助手 | `Ctrl+Shift+B` | 打开AI助手聊天 |
| AI总结 | `Ctrl+Shift+S` | AI总结当前笔记 |
| 智能链接 | `Ctrl+Shift+L` | 智能链接推荐 |
| 重新索引 | `Ctrl+Shift+I` | 重新索引知识库 |

## 🛠️ 常见问题

### Q1: 后端启动失败
**A**: 检查端口占用和依赖安装
```bash
# 检查端口
netstat -tulpn | grep :8000

# 重新安装依赖
pip install -r requirements.txt --force-reinstall
```

### Q2: Elasticsearch 连接失败
**A**: 确认 Elasticsearch 服务状态
```bash
# 检查服务
curl http://localhost:9200/_cluster/health

# 重启服务
docker restart brain-elasticsearch
```

### Q3: Ollama 模型下载失败
**A**: 检查网络连接和存储空间
```bash
# 查看已下载模型
ollama list

# 手动下载
ollama pull qwen2.5:7b --verbose
```

### Q4: 插件无法连接后端
**A**: 检查网络和CORS配置
```bash
# 测试连接
curl http://localhost:8000/health

# 检查防火墙设置
```

### Q5: 搜索结果为空
**A**: 确认数据已索引
```bash
# 检查索引状态
curl "http://localhost:9200/_cat/indices?v"

# 重新索引
curl -X POST "http://localhost:8000/api/v1/index" \
  -H "Content-Type: application/json" \
  -d '{"vault_path": "/path/to/vault", "force_reindex": true}'
```

## 📊 性能优化

### 1. 内存优化
```env
# 减少 Elasticsearch 内存使用
ES_JAVA_OPTS="-Xms512m -Xmx1g"

# 调整批处理大小
CHUNK_SIZE=256
BATCH_SIZE=5
```

### 2. 响应速度优化
```env
# 启用缓存
CACHE_ENABLED=true
CACHE_TTL=3600

# 调整搜索参数
SEARCH_RESULTS_LIMIT=10
```

### 3. GPU 加速（如果可用）
```bash
# 检查 CUDA 支持
nvidia-smi

# 使用 GPU 版本的依赖
pip install torch torchvision torchaudio --index-url https://download.pytorch.org/whl/cu118
```

## 🔄 更新和维护

### 更新系统
```bash
# 拉取最新代码
git pull origin main

# 更新后端依赖
cd backend && pip install -r requirements.txt --upgrade

# 重建插件
cd plugin && npm install && npm run build

# 重启服务
docker-compose restart
```

### 备份数据
```bash
# 备份 Elasticsearch 数据
docker exec brain-elasticsearch elasticsearch-dump \
  --input=http://localhost:9200 \
  --output=/backup/es_backup.json

# 备份配置文件
cp backend/.env backup/
```

### 监控日志
```bash
# 查看后端日志
docker-compose logs -f brain-backend

# 查看 Elasticsearch 日志
docker-compose logs -f elasticsearch
```

## 🎯 下一步

恭喜！您已成功部署私人大脑系统。接下来建议：

1. **探索功能**: 尝试不同的搜索和对话功能
2. **优化配置**: 根据使用情况调整参数
3. **扩展知识库**: 导入更多笔记和文档
4. **学习高级用法**: 查看[高级配置指南](advanced_config.md)
5. **参与社区**: 提交反馈和功能建议

需要帮助？
- 📖 查看[完整文档](../README.md)
- 🐛 [报告问题](https://github.com/your-org/brain-system/issues)
- 💬 [加入讨论](https://github.com/your-org/brain-system/discussions)
 