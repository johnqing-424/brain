"""
搜索相关API路由 - Graph-RAG混合搜索
"""

import logging
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from ..retriever.hybrid_retriever import HybridRetriever, SearchRequest, SearchResult

logger = logging.getLogger(__name__)
router = APIRouter()

# 请求/响应模型
class SearchQuery(BaseModel):
    query: str
    top_k: int = 10
    search_type: str = "hybrid"  # 'vector', 'bm25', 'graph', 'hybrid'
    vector_weight: float = 0.4
    bm25_weight: float = 0.4
    graph_weight: float = 0.2
    filters: Optional[Dict] = None
    include_relations: bool = True

class SearchResponse(BaseModel):
    query: str
    total_results: int
    search_type: str
    execution_time: float
    results: List[Dict[str, Any]]

class SearchSuggestionResponse(BaseModel):
    query: str
    suggestions: List[str]

# 全局检索器实例
hybrid_retriever = HybridRetriever()

@router.on_event("startup")
async def init_search():
    """初始化搜索系统"""
    try:
        await hybrid_retriever.initialize()
        logger.info("✅ 搜索系统初始化完成")
    except Exception as e:
        logger.error(f"搜索系统初始化失败: {e}")

@router.post("/api/v1/search", response_model=SearchResponse)
async def search_documents(search_query: SearchQuery):
    """主搜索接口 - Graph-RAG混合搜索"""
    try:
        import time
        start_time = time.time()
        
        # 创建搜索请求
        request = SearchRequest(
            query=search_query.query,
            top_k=search_query.top_k,
            search_type=search_query.search_type,
            vector_weight=search_query.vector_weight,
            bm25_weight=search_query.bm25_weight,
            graph_weight=search_query.graph_weight,
            filters=search_query.filters,
            include_relations=search_query.include_relations
        )
        
        # 执行搜索
        results = await hybrid_retriever.search(request)
        
        execution_time = time.time() - start_time
        
        # 转换结果格式
        formatted_results = []
        for result in results:
            formatted_result = {
                "doc_id": result.doc_id,
                "title": result.title,
                "content": result.content[:500] + "..." if len(result.content) > 500 else result.content,
                "path": result.path,
                "score": round(result.score, 4),
                "relevance_type": result.relevance_type,
                "chunk_id": result.chunk_id,
                "highlight": result.highlight,
                "metadata": result.metadata or {},
                "relations": result.relations or []
            }
            formatted_results.append(formatted_result)
        
        return SearchResponse(
            query=search_query.query,
            total_results=len(results),
            search_type=search_query.search_type,
            execution_time=round(execution_time, 3),
            results=formatted_results
        )
        
    except Exception as e:
        logger.error(f"搜索执行失败: {e}")
        raise HTTPException(status_code=500, detail=f"搜索失败: {str(e)}")

@router.get("/api/v1/search/suggestions", response_model=SearchSuggestionResponse)
async def get_search_suggestions(q: str = Query(..., description="搜索查询")):
    """获取搜索建议"""
    try:
        suggestions = await hybrid_retriever.get_search_suggestions(q)
        
        return SearchSuggestionResponse(
            query=q,
            suggestions=suggestions
        )
        
    except Exception as e:
        logger.error(f"获取搜索建议失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/search/test")
async def test_search():
    """测试搜索功能"""
    try:
        # 测试查询
        test_queries = [
            "机器学习",
            "深度学习",
            "人工智能"
        ]
        
        results = []
        for query in test_queries:
            request = SearchRequest(query=query, top_k=3, search_type="hybrid")
            search_results = await hybrid_retriever.search(request)
            
            results.append({
                "query": query,
                "result_count": len(search_results),
                "top_result": {
                    "title": search_results[0].title if search_results else None,
                    "score": round(search_results[0].score, 4) if search_results else 0,
                    "type": search_results[0].relevance_type if search_results else None
                }
            })
        
        return {
            "status": "success",
            "message": "搜索功能测试完成",
            "test_results": results
        }
        
    except Exception as e:
        logger.error(f"搜索测试失败: {e}")
        return {
            "status": "failed",
            "message": f"搜索测试失败: {str(e)}",
            "test_results": []
        }

@router.get("/api/v1/search/types")
async def get_search_types():
    """获取支持的搜索类型"""
    return {
        "search_types": {
            "hybrid": {
                "name": "混合搜索",
                "description": "融合向量相似性、BM25关键词和图谱关系",
                "default_weights": {
                    "vector": 0.4,
                    "bm25": 0.4,
                    "graph": 0.2
                }
            },
            "vector": {
                "name": "向量搜索",
                "description": "基于语义相似性的向量搜索",
                "use_case": "概念和语义相关的查询"
            },
            "bm25": {
                "name": "关键词搜索",
                "description": "基于BM25的精确关键词匹配",
                "use_case": "精确词汇和短语查询"
            },
            "graph": {
                "name": "图谱搜索",
                "description": "基于知识图谱关系的搜索",
                "use_case": "关联发现和链接推荐"
            }
        }
    }

@router.post("/api/v1/search/vector")
async def vector_search(search_query: SearchQuery):
    """纯向量搜索"""
    search_query.search_type = "vector"
    return await search_documents(search_query)

@router.post("/api/v1/search/bm25")
async def bm25_search(search_query: SearchQuery):
    """纯BM25关键词搜索"""
    search_query.search_type = "bm25"
    return await search_documents(search_query)

@router.post("/api/v1/search/graph")
async def graph_search(search_query: SearchQuery):
    """纯图谱关系搜索"""
    search_query.search_type = "graph"
    return await search_documents(search_query)

@router.get("/api/v1/search/stats")
async def get_search_stats():
    """获取搜索系统统计信息"""
    try:
        # 这里可以添加搜索使用统计
        return {
            "search_engine": "Graph-RAG混合搜索",
            "supported_types": ["hybrid", "vector", "bm25", "graph"],
            "features": [
                "语义向量搜索",
                "BM25关键词匹配",
                "知识图谱关系",
                "结果高亮显示",
                "搜索建议",
                "多信号融合排序"
            ],
            "status": "ready"
        }
    except Exception as e:
        logger.error(f"获取搜索统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))