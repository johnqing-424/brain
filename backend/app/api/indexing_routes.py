"""
文档索引相关API路由
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from pathlib import Path

from ..indexer.document_indexer import DocumentIndexer

logger = logging.getLogger(__name__)
router = APIRouter()



# 请求/响应模型
class IndexVaultRequest(BaseModel):
    vault_path: str
    force_reindex: bool = False

class IndexVaultResponse(BaseModel):
    status: str
    message: str
    task_id: Optional[str] = None

class IndexingStatsResponse(BaseModel):
    total_documents: int
    total_embeddings: int
    total_relationships: int
    indices: Dict[str, int]

class IndexingProgressResponse(BaseModel):
    total_files: int
    processed_files: int
    skipped_files: int
    error_files: int
    total_chunks: int
    total_embeddings: int
    total_links: int
    processing_time: float
    status: str

# 全局索引器实例
document_indexer = DocumentIndexer()

# 存储索引任务状态
indexing_tasks = {}

@router.on_event("startup")
async def init_indexer():
    """初始化文档索引器"""
    try:
        await document_indexer.initialize()
        logger.info("✅ 文档索引器API初始化完成")
    except Exception as e:
        logger.error(f"文档索引器API初始化失败: {e}")

@router.post("/api/v1/index/vault", response_model=IndexVaultResponse)
async def index_vault(request: IndexVaultRequest, background_tasks: BackgroundTasks):
    """索引Obsidian vault"""
    try:
        vault_path = Path(request.vault_path)
        if not vault_path.exists():
            raise HTTPException(status_code=404, detail=f"Vault路径不存在: {request.vault_path}")
        
        if not vault_path.is_dir():
            raise HTTPException(status_code=400, detail=f"路径不是目录: {request.vault_path}")
        
        # 生成任务ID
        import uuid
        task_id = str(uuid.uuid4())
        
        # 初始化任务状态
        indexing_tasks[task_id] = {
            "status": "starting",
            "vault_path": str(vault_path),
            "force_reindex": request.force_reindex,
            "start_time": None,
            "end_time": None,
            "result": None,
            "error": None
        }
        
        # 在后台启动索引任务
        background_tasks.add_task(
            _run_indexing_task,
            task_id,
            str(vault_path),
            request.force_reindex
        )
        
        return IndexVaultResponse(
            status="started",
            message=f"索引任务已启动，任务ID: {task_id}",
            task_id=task_id
        )
        
    except Exception as e:
        logger.error(f"启动索引任务失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/index/status/{task_id}", response_model=IndexingProgressResponse)
async def get_indexing_status(task_id: str):
    """获取索引任务状态"""
    try:
        if task_id not in indexing_tasks:
            raise HTTPException(status_code=404, detail=f"任务不存在: {task_id}")
        
        task = indexing_tasks[task_id]
        
        if task["status"] == "completed" and task["result"]:
            result = task["result"]
            return IndexingProgressResponse(
                total_files=result.get("total_files", 0),
                processed_files=result.get("processed_files", 0),
                skipped_files=result.get("skipped_files", 0),
                error_files=result.get("error_files", 0),
                total_chunks=result.get("total_chunks", 0),
                total_embeddings=result.get("total_embeddings", 0),
                total_links=result.get("total_links", 0),
                processing_time=result.get("processing_time", 0),
                status=task["status"]
            )
        else:
            return IndexingProgressResponse(
                total_files=0,
                processed_files=0,
                skipped_files=0,
                error_files=0,
                total_chunks=0,
                total_embeddings=0,
                total_links=0,
                processing_time=0,
                status=task["status"]
            )
        
    except Exception as e:
        logger.error(f"获取索引状态失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/index/stats", response_model=IndexingStatsResponse)
async def get_indexing_stats():
    """获取索引统计信息"""
    try:
        stats = await document_indexer.get_indexing_stats()
        
        return IndexingStatsResponse(
            total_documents=stats.get("total_documents", 0),
            total_embeddings=stats.get("total_embeddings", 0),
            total_relationships=stats.get("total_relationships", 0),
            indices=stats.get("indices", {})
        )
        
    except Exception as e:
        logger.error(f"获取索引统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/index/clear")
async def clear_indices():
    """清空所有索引数据"""
    try:
        # 重新初始化索引器来清空数据
        await document_indexer._clear_indices()
        await document_indexer._ensure_indices_exist()
        
        return {
            "status": "success",
            "message": "所有索引数据已清空"
        }
        
    except Exception as e:
        logger.error(f"清空索引失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/index/test")
async def test_indexing():
    """测试索引功能"""
    try:
        # 测试示例vault
        test_vault = Path("/vault")
        if not test_vault.exists():
            return {
                "status": "skipped",
                "message": "测试vault不存在，跳过测试",
                "test_vault": str(test_vault)
            }
        
        # 执行测试索引
        result = await document_indexer.index_vault(str(test_vault), force_reindex=True)
        
        return {
            "status": "success",
            "message": "索引测试完成",
            "test_vault": str(test_vault),
            "result": result
        }
        
    except Exception as e:
        logger.error(f"索引测试失败: {e}")
        return {
            "status": "failed",
            "message": f"索引测试失败: {str(e)}",
            "error": str(e)
        }

async def _run_indexing_task(task_id: str, vault_path: str, force_reindex: bool):
    """后台运行索引任务"""
    try:
        from datetime import datetime
        
        # 更新任务状态
        indexing_tasks[task_id]["status"] = "running"
        indexing_tasks[task_id]["start_time"] = datetime.now()
        
        logger.info(f"开始执行索引任务 {task_id}: {vault_path}")
        
        # 执行索引
        result = await document_indexer.index_vault(vault_path, force_reindex)
        
        # 更新任务状态
        indexing_tasks[task_id]["status"] = "completed"
        indexing_tasks[task_id]["end_time"] = datetime.now()
        indexing_tasks[task_id]["result"] = result
        
        logger.info(f"索引任务完成 {task_id}: {result}")
        
    except Exception as e:
        # 更新任务状态
        indexing_tasks[task_id]["status"] = "failed"
        indexing_tasks[task_id]["error"] = str(e)
        indexing_tasks[task_id]["end_time"] = datetime.now()
        
        logger.error(f"索引任务失败 {task_id}: {e}")

@router.get("/api/v1/index/tasks")
async def get_all_tasks():
    """获取所有索引任务状态"""
    try:
        return {
            "total_tasks": len(indexing_tasks),
            "tasks": indexing_tasks
        }
    except Exception as e:
        logger.error(f"获取任务列表失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))