"""
增强版后端入口 - 支持在线LLM API
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import logging
import asyncio

# 导入增强版API路由
from app.api.routes_enhanced import router as api_router
from app.api.indexing_routes import router as indexing_router
from app.api.search_routes import router as search_router
from app.api.qa_routes import router as qa_router
# from app.middleware.performance_monitor import PerformanceMiddleware, monitor_router, record_system_metrics_periodically

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="私人大脑系统 - 阶段3版",
    description="基于Graph-RAG混合搜索的智能知识管理系统",
    version="3.0.0-stage3",
    openapi_url="/api/v1/openapi.json"
)

# 配置CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 添加性能监控中间件
# app.add_middleware(PerformanceMiddleware)

# 添加全局OPTIONS处理器
@app.options("/{path:path}")
async def options_handler(path: str):
    """处理所有OPTIONS预检请求"""
    return {"message": "OK"}

# 包含API路由
app.include_router(api_router)
app.include_router(indexing_router)
app.include_router(search_router)
app.include_router(qa_router)
# app.include_router(monitor_router)  # 性能监控路由

# 响应模型
class HealthResponse(BaseModel):
    status: str
    message: str
    version: str = "3.0.0-stage3"
    features: list = [
        "Graph-RAG混合搜索",
        "向量语义搜索",
        "BM25关键词搜索",
        "知识图谱关系搜索",
        "多信号融合排序",
        "智能搜索建议",
        "完整文档索引",
        "在线LLM API支持"
    ]

@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "私人大脑系统 API - 阶段3版",
        "version": "3.0.0-stage3",
        "status": "running",
        "features": [
            "Graph-RAG混合搜索",
            "向量语义搜索",
            "BM25关键词搜索",
            "知识图谱关系搜索",
            "多信号融合排序",
            "智能搜索建议",
            "完整文档索引",
            "在线LLM API支持"
        ],
        "api_docs": "/docs",
        "main_apis": {
            "search": "/api/v1/search",
            "qa": "/api/v1/qa/ask",
            "indexing": "/api/v1/index",
            "llm": "/api/v1/llm/providers"
        },
        "search_types": ["hybrid", "vector", "bm25", "graph"]
    }

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查"""
    try:
        return HealthResponse(
            status="healthy",
            message="阶段3版运行正常 - 支持Graph-RAG混合搜索和智能问答"
        )
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return HealthResponse(
            status="degraded",
            message=f"系统异常: {str(e)}"
        )

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8001)