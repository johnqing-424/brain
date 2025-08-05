"""
简化的后端入口 - 用于快速验证
"""

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import logging

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# 创建FastAPI应用
app = FastAPI(
    title="私人大脑系统 - 轻量级版本",
    description="基于Elasticsearch + AI的知识管理系统",
    version="1.0.0-lite",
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

# 响应模型
class HealthResponse(BaseModel):
    status: str
    message: str
    version: str = "1.0.0-lite"

class StatsResponse(BaseModel):
    total_documents: int = 0
    total_embeddings: int = 0
    message: str = "轻量级版本，数据统计功能待实现"

@app.get("/")
async def root():
    """根路径"""
    return {
        "message": "私人大脑系统 API",
        "version": "1.0.0-lite",
        "status": "running"
    }

@app.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查"""
    try:
        # 简化的健康检查
        return HealthResponse(
            status="healthy",
            message="轻量级版本运行正常"
        )
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return HealthResponse(
            status="degraded",
            message=f"系统异常: {str(e)}"
        )

@app.get("/api/v1/health", response_model=HealthResponse)
async def api_health_check():
    """API健康检查"""
    return await health_check()

@app.get("/api/v1/stats", response_model=StatsResponse)
async def get_stats():
    """获取系统统计"""
    return StatsResponse()

@app.post("/api/v1/search")
async def search_documents():
    """搜索文档（占位符）"""
    return {
        "message": "搜索功能将在完整版本中提供",
        "version": "lite",
        "results": []
    }

@app.post("/api/v1/query")
async def query_brain():
    """查询大脑（占位符）"""
    return {
        "message": "AI查询功能将在完整版本中提供",
        "version": "lite",
        "answer": "轻量级版本暂不支持AI查询，请等待完整版本。"
    }

@app.post("/api/v1/index")
async def index_vault():
    """索引vault（占位符）"""
    return {
        "message": "索引功能将在完整版本中提供",
        "version": "lite",
        "status": "not_implemented"
    }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)