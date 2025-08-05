"""
API路由 - RESTful接口
"""

import logging
from typing import Optional, List, Dict, Any
from pathlib import Path

from fastapi import APIRouter, HTTPException, BackgroundTasks, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ..core.elasticsearch_client import ElasticsearchClient
from ..indexer.embeddings import EmbeddingManager
from ..indexer.indexer import DocumentIndexer
from ..retriever.hybrid_retriever import HybridRetriever
from ..llm.providers import LLMManager
from ..agent.brain_agent import BrainAgent

logger = logging.getLogger(__name__)

# 路由器
router = APIRouter()

# 请求/响应模型
class IndexRequest(BaseModel):
    vault_path: str
    force_reindex: bool = False

class QueryRequest(BaseModel):
    question: str
    filters: Optional[Dict] = None
    max_tokens: Optional[int] = None
    stream: bool = False
    context: Optional[Dict] = None

class SearchRequest(BaseModel):
    query: str
    filters: Optional[Dict] = None
    size: int = 10
    weights: Optional[Dict] = None

class SummaryRequest(BaseModel):
    content: str
    max_length: int = 200

class LinkSuggestionRequest(BaseModel):
    content: str
    existing_notes: List[str]

# 依赖注入
async def get_services(request: Request):
    """获取服务实例"""
    return {
        "es_client": request.app.state.es_client,
        "embedding_manager": getattr(request.app.state, 'embedding_manager', None),
        "indexer": getattr(request.app.state, 'indexer', None),
        "retriever": getattr(request.app.state, 'retriever', None),
        "llm_manager": getattr(request.app.state, 'llm_manager', None),
        "agent": getattr(request.app.state, 'agent', None)
    }

@router.on_event("startup")
async def initialize_services():
    """初始化服务"""
    logger.info("🚀 初始化API服务...")
    # 注意：实际的初始化在main.py的lifespan中完成
    pass

# 健康检查
@router.get("/health")
async def health_check(services: Dict = Depends(get_services)):
    """健康检查"""
    try:
        es_client = services["es_client"]
        es_health = await es_client.ping()
        
        return {
            "status": "healthy",
            "services": {
                "elasticsearch": "connected" if es_health else "disconnected",
                "embedding_manager": "ready" if services["embedding_manager"] else "not_ready",
                "llm_manager": "ready" if services["llm_manager"] else "not_ready",
                "agent": "ready" if services["agent"] else "not_ready"
            }
        }
    except Exception as e:
        raise HTTPException(status_code=503, detail=f"服务不健康: {str(e)}")

# 索引相关API
@router.post("/index")
async def index_vault(
    request: IndexRequest,
    background_tasks: BackgroundTasks,
    services: Dict = Depends(get_services)
):
    """索引Vault"""
    try:
        indexer = services.get("indexer")
        if not indexer:
            # 临时创建索引器
            es_client = services["es_client"]
            embedding_manager = EmbeddingManager()
            await embedding_manager.initialize()
            indexer = DocumentIndexer(es_client, embedding_manager)
        
        vault_path = Path(request.vault_path)
        if not vault_path.exists():
            raise HTTPException(status_code=404, detail=f"Vault路径不存在: {request.vault_path}")
        
        # 异步执行索引任务
        background_tasks.add_task(
            _index_vault_task,
            indexer,
            vault_path,
            request.force_reindex
        )
        
        return {
            "message": "索引任务已启动",
            "vault_path": str(vault_path),
            "force_reindex": request.force_reindex
        }
        
    except Exception as e:
        logger.error(f"索引启动失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def _index_vault_task(indexer: DocumentIndexer, vault_path: Path, force_reindex: bool):
    """后台索引任务"""
    try:
        result = await indexer.index_vault(vault_path, force_reindex)
        logger.info(f"索引完成: {result}")
    except Exception as e:
        logger.error(f"后台索引失败: {e}")

@router.post("/index/file")
async def index_single_file(
    file_path: str,
    services: Dict = Depends(get_services)
):
    """索引单个文件"""
    try:
        indexer = services.get("indexer")
        if not indexer:
            es_client = services["es_client"]
            embedding_manager = EmbeddingManager()
            await embedding_manager.initialize()
            indexer = DocumentIndexer(es_client, embedding_manager)
        
        file_path_obj = Path(file_path)
        if not file_path_obj.exists():
            raise HTTPException(status_code=404, detail=f"文件不存在: {file_path}")
        
        result = await indexer.index_single_file(file_path_obj)
        return result
        
    except Exception as e:
        logger.error(f"文件索引失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.delete("/documents/{doc_id}")
async def delete_document(
    doc_id: str,
    services: Dict = Depends(get_services)
):
    """删除文档"""
    try:
        es_client = services["es_client"]
        await es_client.delete_document(doc_id)
        
        return {"message": f"文档 {doc_id} 已删除"}
        
    except Exception as e:
        logger.error(f"文档删除失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# 搜索相关API
@router.post("/search")
async def search_documents(
    request: SearchRequest,
    services: Dict = Depends(get_services)
):
    """搜索文档"""
    try:
        retriever = services.get("retriever")
        if not retriever:
            es_client = services["es_client"]
            embedding_manager = EmbeddingManager()
            await embedding_manager.initialize()
            retriever = HybridRetriever(es_client, embedding_manager)
        
        results = await retriever.search(
            query=request.query,
            filters=request.filters,
            weights=request.weights,
            size=request.size
        )
        
        return results
        
    except Exception as e:
        logger.error(f"搜索失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/documents/{doc_id}/similar")
async def find_similar_documents(
    doc_id: str,
    size: int = 5,
    services: Dict = Depends(get_services)
):
    """查找相似文档"""
    try:
        retriever = services.get("retriever")
        if not retriever:
            es_client = services["es_client"]
            embedding_manager = EmbeddingManager()
            await embedding_manager.initialize()
            retriever = HybridRetriever(es_client, embedding_manager)
        
        similar_docs = await retriever.find_similar_documents(doc_id, size)
        
        return {
            "doc_id": doc_id,
            "similar_documents": similar_docs
        }
        
    except Exception as e:
        logger.error(f"相似文档搜索失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# AI相关API
@router.post("/query")
async def query_brain(
    request: QueryRequest,
    services: Dict = Depends(get_services)
):
    """查询智能大脑"""
    try:
        agent = services.get("agent")
        if not agent:
            # 临时创建Agent
            es_client = services["es_client"]
            embedding_manager = EmbeddingManager()
            await embedding_manager.initialize()
            retriever = HybridRetriever(es_client, embedding_manager)
            llm_manager = LLMManager()
            await llm_manager.initialize()
            agent = BrainAgent(retriever, llm_manager, es_client)
            await agent.initialize()
        
        if request.stream:
            return StreamingResponse(
                _stream_query_response(agent, request),
                media_type="text/plain"
            )
        else:
            result = await agent.query(
                question=request.question,
                context=request.context,
                max_tokens=request.max_tokens,
                stream=False
            )
            return result
        
    except Exception as e:
        logger.error(f"AI查询失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def _stream_query_response(agent: BrainAgent, request: QueryRequest):
    """流式响应生成器"""
    try:
        async for chunk in agent.query(
            question=request.question,
            context=request.context,
            max_tokens=request.max_tokens,
            stream=True
        ):
            yield f"data: {chunk}\n\n"
    except Exception as e:
        yield f"data: {{\"error\": \"{str(e)}\"}}\n\n"

@router.post("/summarize")
async def generate_summary(
    request: SummaryRequest,
    services: Dict = Depends(get_services)
):
    """生成内容摘要"""
    try:
        llm_manager = services.get("llm_manager")
        if not llm_manager:
            llm_manager = LLMManager()
            await llm_manager.initialize()
        
        summary = await llm_manager.generate_summary(
            content=request.content,
            max_length=request.max_length
        )
        
        return {
            "original_length": len(request.content),
            "summary_length": len(summary),
            "summary": summary
        }
        
    except Exception as e:
        logger.error(f"摘要生成失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/suggest-links")
async def suggest_links(
    request: LinkSuggestionRequest,
    services: Dict = Depends(get_services)
):
    """推荐相关链接"""
    try:
        llm_manager = services.get("llm_manager")
        if not llm_manager:
            llm_manager = LLMManager()
            await llm_manager.initialize()
        
        suggestions = await llm_manager.suggest_links(
            content=request.content,
            existing_notes=request.existing_notes
        )
        
        return {
            "suggestions": suggestions,
            "count": len(suggestions)
        }
        
    except Exception as e:
        logger.error(f"链接推荐失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# 图谱相关API
@router.get("/documents/{doc_id}/graph")
async def get_document_graph(
    doc_id: str,
    services: Dict = Depends(get_services)
):
    """获取文档图谱关系"""
    try:
        es_client = services["es_client"]
        graph_data = await es_client.get_document_graph(doc_id)
        
        # 处理图谱数据
        relations = []
        for hit in graph_data["hits"]["hits"]:
            relation = hit["_source"]
            relations.append({
                "source": relation["source_id"],
                "target": relation["target_id"],
                "type": relation["relation_type"],
                "weight": relation.get("weight", 1.0),
                "context": relation.get("context", "")
            })
        
        return {
            "doc_id": doc_id,
            "relations": relations,
            "total_relations": len(relations)
        }
        
    except Exception as e:
        logger.error(f"图谱数据获取失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

# 统计相关API
@router.get("/stats")
async def get_statistics(services: Dict = Depends(get_services)):
    """获取系统统计信息"""
    try:
        es_client = services["es_client"]
        
        # 获取各索引的文档数量
        from ..core.config import INDEX_NAMES
        stats = {}
        
        for index_type, index_name in INDEX_NAMES.items():
            try:
                count_result = await es_client.client.count(index=index_name)
                stats[index_type] = count_result["count"]
            except:
                stats[index_type] = 0
        
        return {
            "total_documents": stats.get("documents", 0),
            "total_embeddings": stats.get("embeddings", 0),
            "total_relations": stats.get("graph", 0),
            "index_stats": stats
        }
        
    except Exception as e:
        logger.error(f"统计信息获取失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
 