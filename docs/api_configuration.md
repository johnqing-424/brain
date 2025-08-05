# 🔑 在线LLM API配置指南

## 📋 概述

私人大脑系统增强版支持多种在线LLM提供者，您可以根据需求配置相应的API密钥。系统将自动检测并初始化可用的提供者。

## 🚀 支持的提供者

| 提供者 | 模型 | 优势 | 成本 |
|--------|------|------|------|
| **千问** | qwen-turbo, qwen-plus, qwen-max | 中文优化，响应快 | 较低 |
| **DeepSeek** | deepseek-chat, deepseek-coder | 编程能力强，性价比高 | 极低 |
| **OpenAI** | gpt-3.5-turbo, gpt-4 | 通用性强，生态完善 | 较高 |
| **Anthropic** | claude-3-haiku, claude-3-sonnet | 安全性好，长文本 | 中等 |

## ⚙️ 配置方法

### 方法1: 环境变量配置

创建 `.env` 文件：

```bash
# 在项目根目录创建
cp backend/config.env.example .env
```

编辑 `.env` 文件，添加API密钥：

```bash
# 千问 (阿里云) 配置
QWEN_API_KEY="your_qwen_api_key_here"
QWEN_MODEL="qwen-turbo"

# DeepSeek 配置
DEEPSEEK_API_KEY="your_deepseek_api_key_here"
DEEPSEEK_MODEL="deepseek-chat"

# OpenAI 配置
OPENAI_API_KEY="your_openai_api_key_here"
OPENAI_MODEL="gpt-3.5-turbo"

# Anthropic 配置
ANTHROPIC_API_KEY="your_anthropic_api_key_here"
ANTHROPIC_MODEL="claude-3-haiku-20240307"

# 设置默认提供者
DEFAULT_LLM_PROVIDER="qwen"
```

### 方法2: Docker环境变量

更新 `docker-compose.yml` 中的环境变量：

```yaml
brain-backend:
  # ... 其他配置
  environment:
    - QWEN_API_KEY=your_qwen_api_key_here
    - DEEPSEEK_API_KEY=your_deepseek_api_key_here
    - OPENAI_API_KEY=your_openai_api_key_here
    - ANTHROPIC_API_KEY=your_anthropic_api_key_here
    - DEFAULT_LLM_PROVIDER=qwen
```

## 🔧 获取API密钥

### 1. 千问API密钥

1. 访问 [阿里云灵积平台](https://dashscope.aliyun.com/)
2. 注册/登录账号
3. 在控制台中获取API Key
4. 新用户通常有免费额度

### 2. DeepSeek API密钥

1. 访问 [DeepSeek开放平台](https://platform.deepseek.com/)
2. 注册账号并完成认证
3. 在API密钥页面创建新密钥
4. 性价比极高，推荐用于日常使用

### 3. OpenAI API密钥

1. 访问 [OpenAI平台](https://platform.openai.com/)
2. 注册账号并绑定支付方式
3. 在API Keys页面创建密钥
4. 需要海外信用卡支付

### 4. Anthropic API密钥

1. 访问 [Anthropic Console](https://console.anthropic.com/)
2. 申请API访问权限
3. 创建API密钥
4. 支持长文本处理

## 🧪 测试配置

### 1. 重启服务

```bash
# 重启后端服务以加载新配置
docker-compose restart brain-backend
```

### 2. 检查提供者状态

```bash
# 查看可用提供者
curl http://localhost:8000/api/v1/llm/providers

# 测试所有提供者
curl http://localhost:8000/api/v1/test/llm
```

### 3. 测试聊天功能

```bash
# 使用默认提供者聊天
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "你好！请介绍一下你的能力。"}
    ]
  }'

# 指定提供者聊天
curl -X POST http://localhost:8000/api/v1/chat \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [
      {"role": "user", "content": "解释一下什么是人工智能"}
    ],
    "provider": "deepseek",
    "temperature": 0.7,
    "max_tokens": 1000
  }'
```

### 4. 智能查询测试

```bash
curl -X POST http://localhost:8000/api/v1/query \
  -H "Content-Type: application/json" \
  -d '{
    "question": "什么是知识图谱？",
    "provider": "qwen",
    "use_rag": true
  }'
```

## 🎯 推荐配置

### 开发测试
```bash
# 推荐使用DeepSeek，性价比最高
DEFAULT_LLM_PROVIDER="deepseek"
DEEPSEEK_API_KEY="your_key"
```

### 生产使用
```bash
# 配置多个提供者，实现冗余
QWEN_API_KEY="your_qwen_key"
DEEPSEEK_API_KEY="your_deepseek_key"
OPENAI_API_KEY="your_openai_key"
DEFAULT_LLM_PROVIDER="qwen"
```

### 中文优化
```bash
# 千问对中文支持最好
DEFAULT_LLM_PROVIDER="qwen"
QWEN_MODEL="qwen-plus"  # 更强的模型
```

## 🔍 故障排除

### 1. 提供者初始化失败

**问题**: 日志显示"LLM提供者初始化失败"

**解决**: 
- 检查API密钥是否正确
- 确认网络连接
- 查看提供者官网状态

### 2. API调用失败

**问题**: 聊天返回错误

**解决**:
- 检查API密钥权限
- 确认余额充足
- 降低请求频率

### 3. 无可用提供者

**问题**: `/api/v1/llm/providers` 返回空列表

**解决**:
- 确认至少配置了一个有效的API密钥
- 重启服务以重新加载配置
- 检查环境变量是否正确设置

### 4. 配置不生效

**问题**: 修改配置后没有变化

**解决**:
```bash
# 重新构建并启动
docker-compose build brain-backend
docker-compose up -d brain-backend

# 或者重启服务
docker-compose restart brain-backend
```

## 📊 监控和调试

### 查看服务状态
```bash
# 检查服务运行状态
docker-compose ps

# 查看后端日志
docker-compose logs brain-backend

# 实时监控日志
docker-compose logs -f brain-backend
```

### API调试
```bash
# 访问API文档
open http://localhost:8000/docs

# 查看系统统计
curl http://localhost:8000/api/v1/stats
```

## 🚀 高级配置

### 模型参数调优

在API调用中可以调整以下参数：

```json
{
  "messages": [...],
  "provider": "qwen",
  "temperature": 0.7,    // 创造性 (0-1)
  "max_tokens": 2000,   // 最大输出长度
  "top_p": 0.9,         // 核采样
  "frequency_penalty": 0 // 重复惩罚
}
```

### 负载均衡

系统支持自动切换提供者，配置多个API密钥后会按优先级使用：

1. qwen (千问)
2. deepseek
3. openai  
4. anthropic

---

**💡 提示**: 建议至少配置2个不同的提供者，以确保服务的可用性和冗余性。