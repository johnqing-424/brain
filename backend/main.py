"""
私人大脑系统 - FastAPI 后端服务
支持Graph-RAG + Hybrid Search + Agentic LLM
"""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.elasticsearch_client import ElasticsearchClient
# from app.api.routes_lite import router as api_router  # 暂时注释

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    logger.info("🧠 启动私人大脑系统...")
    
    # 启动时初始化
    try:
        # 初始化Elasticsearch连接
        es_client = ElasticsearchClient()
        await es_client.initialize()
        app.state.es_client = es_client
        logger.info("✅ Elasticsearch 连接成功")
        
        # 创建必要的索引
        await es_client.create_indices()
        logger.info("✅ Elasticsearch 索引初始化完成")
        
    except Exception as e:
        logger.error(f"❌ 初始化失败: {e}")
        raise
    
    yield
    
    # 关闭时清理
    logger.info("🔄 关闭私人大脑系统...")
    if hasattr(app.state, 'es_client'):
        await app.state.es_client.close()

# 创建FastAPI应用
app = FastAPI(
    title="私人大脑系统 API",
    description="基于Graph-RAG + Hybrid Search的智能知识管理系统",
    version="1.0.0",
    lifespan=lifespan
)

# CORS中间件
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境请限制特定域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(api_router, prefix="/api/v1")

@app.get("/")
async def root():
    """健康检查端点"""
    return {
        "message": "私人大脑系统 API",
        "version": "1.0.0",
        "status": "running",
        "features": [
            "Graph-RAG",
            "Hybrid Search",
            "Agentic LLM",
            "Obsidian Integration"
        ]
    }

@app.get("/health")
async def health_check():
    """详细健康检查"""
    try:
        # 检查Elasticsearch连接
        es_client = app.state.es_client
        es_health = await es_client.ping()
        
        return {
            "status": "healthy",
            "elasticsearch": "connected" if es_health else "disconnected",
            "timestamp": "2024-01-01T00:00:00Z"
        }
    except Exception as e:
        return JSONResponse(
            status_code=503,
            content={
                "status": "unhealthy",
                "error": str(e),
                "timestamp": "2024-01-01T00:00:00Z"
            }
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=settings.DEBUG,
        log_level="info"
    )
