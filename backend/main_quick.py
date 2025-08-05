#!/usr/bin/env python3
"""
快速启动版本 - 跳过大模型下载，只启用LLM API测试
"""

import asyncio
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.llm.providers_enhanced import llm_manager
from app.core.elasticsearch_lite import get_elasticsearch

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="私人大脑系统 - 快速版",
    description="仅LLM API测试，跳过向量模型",
    version="3.0.0-quick",
    docs_url="/docs",
    redoc_url="/redoc"
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    """应用启动事件"""
    logger.info("🚀 快速启动私人大脑系统...")
    
    # 检查Elasticsearch连接
    try:
        es = get_elasticsearch()
        info = await es.info()
        logger.info(f"✅ Elasticsearch连接成功: {info['version']['number']}")
    except Exception as e:
        logger.error(f"❌ Elasticsearch连接失败: {e}")
    
    logger.info("✅ 快速启动完成")

@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "私人大脑系统 - 快速版运行中",
        "version": "3.0.0-quick",
        "status": "running",
        "features": ["LLM API测试", "基础搜索", "配置验证"]
    }

@app.get("/health")
async def health_check():
    """健康检查"""
    return {
        "status": "healthy",
        "message": "快速版运行正常",
        "version": "3.0.0-quick"
    }

@app.get("/api/v1/llm/providers")
async def get_llm_providers():
    """获取LLM提供者信息"""
    try:
        provider_info = llm_manager.get_provider_info()
        provider_status = {}
        
        # 检查每个提供者的配置状态
        for provider_name in ['qwen', 'deepseek', 'openai', 'anthropic']:
            try:
                provider = llm_manager.get_provider(provider_name)
                provider_status[provider_name] = "configured"
            except:
                provider_status[provider_name] = "not_configured"
        
        return {
            **provider_info,
            "provider_status": provider_status
        }
    except Exception as e:
        logger.error(f"获取LLM提供者信息失败: {e}")
        return {
            "available_providers": [],
            "default_provider": None,
            "total_providers": 0,
            "error": str(e)
        }

@app.post("/api/v1/llm/test")
async def test_llm():
    """测试LLM功能"""
    try:
        # 测试消息
        messages = [
            {"role": "user", "content": "你好，请回答：1+1等于几？"}
        ]
        
        # 使用默认提供者
        response = await llm_manager.chat_completion(messages)
        
        return {
            "status": "success",
            "response": response,
            "provider": llm_manager.default_provider
        }
    except Exception as e:
        logger.error(f"LLM测试失败: {e}")
        return {
            "status": "error",
            "error": str(e),
            "provider": llm_manager.default_provider
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        app,
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG
    )