"""
轻量级API路由 - 用于快速验证
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, UploadFile, File, BackgroundTasks
from pydantic import BaseModel
from pathlib import Path
import aiofiles

from ..core.config import settings
from ..core.elasticsearch_lite import get_elasticsearch
from ..indexer.markdown_parser import MarkdownParser
from ..indexer.embeddings_lite import EmbeddingsGenerator
from ..retriever.hybrid_retriever import HybridRetriever

logger = logging.getLogger(__name__)
router = APIRouter()

# 请求/响应模型
class IndexRequest(BaseModel):
    vault_path: str
    force_reindex: bool = False

class QueryRequest(BaseModel):
    question: str
    max_results: int = 5
    use_ai: bool = False  # 轻量级版本先不使用AI

class SearchRequest(BaseModel):
    query: str
    size: int = 10
    filters: Optional[Dict[str, Any]] = None

class HealthResponse(BaseModel):
    status: str
    elasticsearch: bool
    embeddings: bool
    version: str = "1.0.0-lite"

# 全局组件
embeddings_generator = EmbeddingsGenerator()
markdown_parser = MarkdownParser()
hybrid_retriever = None

@router.on_event("startup")
async def startup_event():
    """启动时初始化组件"""
    global hybrid_retriever
    try:
        # 初始化嵌入生成器
        await embeddings_generator.initialize()
        
        # 初始化混合检索器
        es_client = await get_elasticsearch()
        hybrid_retriever = HybridRetriever(es_client)
        
        logger.info("轻量级API组件初始化完成")
    except Exception as e:
        logger.error(f"组件初始化失败: {e}")

@router.get("/health", response_model=HealthResponse)
async def health_check():
    """健康检查"""
    try:
        # 检查ES连接
        es_client = await get_elasticsearch()
        es_healthy = await es_client.ping()
        
        # 检查嵌入生成器
        embeddings_healthy = embeddings_generator.current_model is not None
        
        return HealthResponse(
            status="healthy" if es_healthy and embeddings_healthy else "degraded",
            elasticsearch=es_healthy,
            embeddings=embeddings_healthy
        )
    except Exception as e:
        logger.error(f"健康检查失败: {e}")
        return HealthResponse(
            status="unhealthy",
            elasticsearch=False,
            embeddings=False
        )

@router.get("/api/v1/stats")
async def get_stats():
    """获取系统统计信息"""
    try:
        es_client = await get_elasticsearch()
        
        # 统计文档数量
        total_docs = 0
        total_embeddings = 0
        
        indices = ["brain_documents", "brain_embeddings", "brain_graph"]
        stats = {}
        
        for index in indices:
            try:
                count_result = await es_client.count(index=index)
                count = count_result["count"]
                stats[index] = count
                
                if index == "brain_documents":
                    total_docs = count
                elif index == "brain_embeddings":
                    total_embeddings = count
                    
            except Exception:
                stats[index] = 0
        
        return {
            "total_documents": total_docs,
            "total_embeddings": total_embeddings,
            "total_relations": stats.get("brain_graph", 0),
            "indices": stats,
            "status": "lite_version"
        }
        
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/index")
async def index_vault(request: IndexRequest, background_tasks: BackgroundTasks):
    """索引Obsidian vault"""
    try:
        vault_path = Path(request.vault_path)
        if not vault_path.exists():
            raise HTTPException(status_code=404, detail="Vault路径不存在")
        
        # 在后台处理索引任务
        background_tasks.add_task(
            _index_vault_task,
            str(vault_path),
            request.force_reindex
        )
        
        return {
            "message": "索引任务已启动",
            "vault_path": str(vault_path),
            "status": "processing"
        }
        
    except Exception as e:
        logger.error(f"索引请求失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

async def _index_vault_task(vault_path: str, force_reindex: bool):
    """后台索引任务"""
    try:
        es_client = await get_elasticsearch()
        
        # 如果强制重新索引，删除现有索引
        if force_reindex:
            indices = ["brain_documents", "brain_embeddings", "brain_graph"]
            for index in indices:
                try:
                    await es_client.indices.delete(index=index)
                    logger.info(f"已删除索引: {index}")
                except Exception:
                    pass
        
        # 创建索引
        await _create_indices(es_client)
        
        # 处理Markdown文件
        vault = Path(vault_path)
        md_files = list(vault.glob("**/*.md"))
        
        for md_file in md_files:
            try:
                await _process_markdown_file(es_client, md_file)
                logger.info(f"已处理文件: {md_file}")
            except Exception as e:
                logger.error(f"处理文件失败 {md_file}: {e}")
        
        logger.info(f"索引完成，共处理 {len(md_files)} 个文件")
        
    except Exception as e:
        logger.error(f"索引任务失败: {e}")

async def _create_indices(es_client):
    """创建Elasticsearch索引"""
    
    # 文档索引
    documents_mapping = {
        "mappings": {
            "properties": {
                "title": {"type": "text", "analyzer": "standard"},
                "content": {"type": "text", "analyzer": "standard"},
                "path": {"type": "keyword"},
                "tags": {"type": "keyword"},
                "created_at": {"type": "date"},
                "updated_at": {"type": "date"},
                "metadata": {"type": "object"}
            }
        }
    }
    
    # 嵌入索引
    embeddings_mapping = {
        "mappings": {
            "properties": {
                "doc_id": {"type": "keyword"},
                "chunk_id": {"type": "keyword"},
                "text": {"type": "text"},
                "vector": {"type": "dense_vector", "dims": 384},
                "metadata": {"type": "object"}
            }
        }
    }
    
    # 图谱索引
    graph_mapping = {
        "mappings": {
            "properties": {
                "source": {"type": "keyword"},
                "target": {"type": "keyword"},
                "type": {"type": "keyword"},
                "weight": {"type": "float"},
                "metadata": {"type": "object"}
            }
        }
    }
    
    indices = [
        ("brain_documents", documents_mapping),
        ("brain_embeddings", embeddings_mapping),
        ("brain_graph", graph_mapping)
    ]
    
    for index_name, mapping in indices:
        try:
            await es_client.indices.create(index=index_name, body=mapping)
            logger.info(f"已创建索引: {index_name}")
        except Exception as e:
            if "already_exists" not in str(e):
                logger.error(f"创建索引失败 {index_name}: {e}")

async def _process_markdown_file(es_client, file_path: Path):
    """处理单个Markdown文件"""
    try:
        # 读取文件
        async with aiofiles.open(file_path, 'r', encoding='utf-8') as f:
            content = await f.read()
        
        # 解析Markdown
        doc_data = markdown_parser.parse_document(content, str(file_path))
        
        # 索引文档
        await es_client.index(
            index="brain_documents",
            id=doc_data["id"],
            body=doc_data
        )
        
        # 生成嵌入并索引
        if doc_data.get("chunks"):
            chunk_texts = [chunk["content"] for chunk in doc_data["chunks"]]
            embeddings = await embeddings_generator.generate_embeddings(chunk_texts)
            
            for chunk, embedding in zip(doc_data["chunks"], embeddings):
                embedding_doc = {
                    "doc_id": doc_data["id"],
                    "chunk_id": chunk["id"],
                    "text": chunk["content"],
                    "vector": embedding,
                    "metadata": chunk.get("metadata", {})
                }
                
                await es_client.index(
                    index="brain_embeddings",
                    id=f"{doc_data['id']}_{chunk['id']}",
                    body=embedding_doc
                )
        
        # 索引链接关系
        if doc_data.get("links"):
            for link in doc_data["links"]:
                graph_doc = {
                    "source": doc_data["id"],
                    "target": link["target"],
                    "type": link["type"],
                    "weight": 1.0,
                    "metadata": {"source_file": str(file_path)}
                }
                
                await es_client.index(
                    index="brain_graph",
                    body=graph_doc
                )
        
    except Exception as e:
        logger.error(f"处理文件失败 {file_path}: {e}")
        raise

@router.post("/api/v1/search")
async def search_documents(request: SearchRequest):
    """搜索文档"""
    try:
        if not hybrid_retriever:
            raise HTTPException(status_code=503, detail="检索器未初始化")
        
        # 执行混合搜索
        results = await hybrid_retriever.search(
            query=request.query,
            size=request.size,
            filters=request.filters
        )
        
        return {
            "query": request.query,
            "total_results": len(results),
            "results": results
        }
        
    except Exception as e:
        logger.error(f"搜索失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/query")
async def query_brain(request: QueryRequest):
    """查询大脑系统（轻量级版本）"""
    try:
        if not hybrid_retriever:
            raise HTTPException(status_code=503, detail="检索器未初始化")
        
        # 执行搜索
        search_results = await hybrid_retriever.search(
            query=request.question,
            size=request.max_results
        )
        
        # 轻量级版本：直接返回搜索结果，不进行AI推理
        if request.use_ai:
            # TODO: 后续版本中添加AI推理
            answer = f"基于搜索结果，找到了 {len(search_results)} 个相关文档。AI推理功能将在完整版本中提供。"
        else:
            # 简单的基于关键词的回答
            if search_results:
                top_result = search_results[0]
                answer = f"找到相关内容：{top_result.get('text', '')[:200]}..."
            else:
                answer = "没有找到相关信息。"
        
        return {
            "question": request.question,
            "answer": answer,
            "sources": search_results,
            "reasoning_steps": [
                "1. 解析用户问题",
                "2. 执行混合搜索",
                "3. 整理搜索结果"
            ],
            "version": "lite"
        }
        
    except Exception as e:
        logger.error(f"查询失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/links/{doc_id}")
async def get_document_links(doc_id: str):
    """获取文档的链接关系"""
    try:
        es_client = await get_elasticsearch()
        
        # 查找所有相关的链接
        query = {
            "bool": {
                "should": [
                    {"term": {"source": doc_id}},
                    {"term": {"target": doc_id}}
                ]
            }
        }
        
        result = await es_client.search(
            index="brain_graph",
            body={"query": query, "size": 100}
        )
        
        links = []
        for hit in result["hits"]["hits"]:
            links.append(hit["_source"])
        
        return {
            "doc_id": doc_id,
            "links": links,
            "total": len(links)
        }
        
    except Exception as e:
        logger.error(f"获取链接失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))
 