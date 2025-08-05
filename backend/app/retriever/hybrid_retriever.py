"""
Graph-RAG混合检索器 - 融合向量搜索、BM25和图谱关系
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import numpy as np
from datetime import datetime
import json

from ..core.elasticsearch_lite import get_elasticsearch
from ..indexer.embeddings_enhanced import EnhancedEmbeddingsGenerator

logger = logging.getLogger(__name__)

@dataclass
class SearchResult:
    """搜索结果数据类"""
    doc_id: str
    title: str
    content: str
    path: str
    score: float
    relevance_type: str  # 'vector', 'bm25', 'graph', 'hybrid'
    chunk_id: Optional[int] = None
    highlight: Optional[str] = None
    metadata: Optional[Dict] = None
    relations: Optional[List[Dict]] = None

@dataclass
class SearchRequest:
    """搜索请求数据类"""
    query: str
    top_k: int = 10
    search_type: str = "hybrid"  # 'vector', 'bm25', 'graph', 'hybrid'
    vector_weight: float = 0.4
    bm25_weight: float = 0.4
    graph_weight: float = 0.2
    filters: Optional[Dict] = None
    include_relations: bool = True

class HybridRetriever:
    """Graph-RAG混合检索器"""
    
    def __init__(self):
        self.es_client = None
        self.embeddings_generator = EnhancedEmbeddingsGenerator()
        self._index_prefix = "brain"
        self._initialized = False
        
    async def initialize(self):
        """初始化检索器"""
        try:
            # 初始化ES客户端
            self.es_client = await get_elasticsearch()
            
            # 初始化嵌入生成器
            await self.embeddings_generator.initialize("sentence_transformers")
            
            self._initialized = True
            logger.info("✅ 混合检索器初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"混合检索器初始化失败: {e}")
            return False
    
    async def search(self, request: SearchRequest) -> List[SearchResult]:
        """执行混合搜索"""
        if not self._initialized:
            await self.initialize()
        
        try:
            if request.search_type == "vector":
                return await self._vector_search(request)
            elif request.search_type == "bm25":
                return await self._bm25_search(request)
            elif request.search_type == "graph":
                return await self._graph_search(request)
            else:  # hybrid
                return await self._hybrid_search(request)
                
        except Exception as e:
            logger.error(f"搜索执行失败: {e}")
            return []
    
    async def _hybrid_search(self, request: SearchRequest) -> List[SearchResult]:
        """混合搜索 - 融合向量、BM25和图谱"""
        try:
            # 并行执行三种搜索
            vector_task = self._vector_search(request)
            bm25_task = self._bm25_search(request)
            graph_task = self._graph_search(request)
            
            vector_results, bm25_results, graph_results = await asyncio.gather(
                vector_task, bm25_task, graph_task, return_exceptions=True
            )
            
            # 处理异常结果
            if isinstance(vector_results, Exception):
                logger.warning(f"向量搜索失败: {vector_results}")
                vector_results = []
            
            if isinstance(bm25_results, Exception):
                logger.warning(f"BM25搜索失败: {bm25_results}")
                bm25_results = []
                
            if isinstance(graph_results, Exception):
                logger.warning(f"图谱搜索失败: {graph_results}")
                graph_results = []
            
            # 融合结果
            fused_results = await self._fuse_search_results(
                vector_results, bm25_results, graph_results, request
            )
            
            logger.info(f"混合搜索完成: 向量{len(vector_results)} + BM25{len(bm25_results)} + 图谱{len(graph_results)} -> 融合{len(fused_results)}")
            
            return fused_results[:request.top_k]
            
        except Exception as e:
            logger.error(f"混合搜索失败: {e}")
            return []
    
    async def _vector_search(self, request: SearchRequest) -> List[SearchResult]:
        """向量相似性搜索"""
        try:
            # 生成查询向量
            query_embedding = await self.embeddings_generator.generate_embeddings([request.query])
            if not query_embedding:
                return []
            
            query_vector = query_embedding[0]
            
            # 构建向量搜索查询
            search_body = {
                "query": {
                    "script_score": {
                        "query": {"match_all": {}},
                        "script": {
                            "source": "cosineSimilarity(params.query_vector, 'vector') + 1.0",
                            "params": {"query_vector": query_vector}
                        }
                    }
                },
                "size": request.top_k * 2,  # 获取更多结果用于融合
                "_source": ["doc_id", "content", "chunk_id", "metadata"]
            }
            
            # 执行搜索
            response = await self.es_client.search(
                index=f"{self._index_prefix}_embeddings",
                body=search_body
            )
            
            # 处理结果
            results = []
            for hit in response["hits"]["hits"]:
                source = hit["_source"]
                
                # 获取文档详细信息
                doc_info = await self._get_document_info(source["doc_id"])
                
                result = SearchResult(
                    doc_id=source["doc_id"],
                    title=doc_info.get("title", ""),
                    content=source["content"],
                    path=doc_info.get("path", ""),
                    score=hit["_score"],
                    relevance_type="vector",
                    chunk_id=source.get("chunk_id"),
                    metadata=source.get("metadata", {})
                )
                results.append(result)
            
            logger.debug(f"向量搜索完成: {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"向量搜索失败: {e}")
            return []
    
    async def _bm25_search(self, request: SearchRequest) -> List[SearchResult]:
        """BM25关键词搜索"""
        try:
            # 构建BM25搜索查询
            search_body = {
                "query": {
                    "multi_match": {
                        "query": request.query,
                        "fields": ["title^2", "content"],
                        "type": "best_fields",
                        "fuzziness": "AUTO"
                    }
                },
                "size": request.top_k * 2,
                "highlight": {
                    "fields": {
                        "content": {
                            "fragment_size": 150,
                            "number_of_fragments": 1,
                            "pre_tags": ["<mark>"],
                            "post_tags": ["</mark>"]
                        }
                    }
                }
            }
            
            # 执行搜索
            response = await self.es_client.search(
                index=f"{self._index_prefix}_documents",
                body=search_body
            )
            
            # 处理结果
            results = []
            for hit in response["hits"]["hits"]:
                source = hit["_source"]
                
                # 提取高亮
                highlight = ""
                if "highlight" in hit and "content" in hit["highlight"]:
                    highlight = hit["highlight"]["content"][0]
                
                result = SearchResult(
                    doc_id=hit["_id"],
                    title=source.get("title", ""),
                    content=source.get("content", ""),
                    path=source.get("path", ""),
                    score=hit["_score"],
                    relevance_type="bm25",
                    highlight=highlight,
                    metadata={
                        "word_count": source.get("word_count", 0),
                        "tags": source.get("tags", [])
                    }
                )
                results.append(result)
            
            logger.debug(f"BM25搜索完成: {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"BM25搜索失败: {e}")
            return []
    
    async def _graph_search(self, request: SearchRequest) -> List[SearchResult]:
        """基于图谱关系的搜索"""
        try:
            # 查找与查询相关的节点
            related_docs = await self._find_related_documents(request.query)
            
            if not related_docs:
                return []
            
            # 基于关系强度排序
            sorted_docs = sorted(related_docs, key=lambda x: x['relevance_score'], reverse=True)
            
            # 构建结果
            results = []
            for doc in sorted_docs[:request.top_k * 2]:
                doc_info = await self._get_document_info(doc['doc_id'])
                
                if doc_info:
                    result = SearchResult(
                        doc_id=doc['doc_id'],
                        title=doc_info.get("title", ""),
                        content=doc_info.get("content", "")[:300] + "...",  # 截取预览
                        path=doc_info.get("path", ""),
                        score=doc['relevance_score'],
                        relevance_type="graph",
                        relations=doc.get('relations', []),
                        metadata={
                            "relation_types": doc.get('relation_types', []),
                            "relation_count": len(doc.get('relations', []))
                        }
                    )
                    results.append(result)
            
            logger.debug(f"图谱搜索完成: {len(results)} 个结果")
            return results
            
        except Exception as e:
            logger.error(f"图谱搜索失败: {e}")
            return []
    
    async def _find_related_documents(self, query: str) -> List[Dict]:
        """查找与查询相关的文档"""
        try:
            # 查找直接匹配的链接和标签
            search_body = {
                "query": {
                    "bool": {
                        "should": [
                            {"wildcard": {"target_doc": f"*{query.lower()}*"}},
                            {"wildcard": {"target_tag": f"*{query.lower()}*"}},
                            {"match": {"link_text": query}}
                        ]
                    }
                },
                "size": 100
            }
            
            response = await self.es_client.search(
                index=f"{self._index_prefix}_graph",
                body=search_body
            )
            
            # 聚合相关文档
            doc_scores = {}
            doc_relations = {}
            
            for hit in response["hits"]["hits"]:
                source = hit["_source"]
                doc_id = source["source_doc"]
                weight = source.get("weight", 1.0)
                link_type = source.get("link_type", "unknown")
                
                if doc_id not in doc_scores:
                    doc_scores[doc_id] = 0
                    doc_relations[doc_id] = []
                
                doc_scores[doc_id] += weight * hit["_score"]
                doc_relations[doc_id].append({
                    "type": link_type,
                    "target": source.get("target_doc", source.get("target_tag", "")),
                    "weight": weight
                })
            
            # 构建结果
            related_docs = []
            for doc_id, score in doc_scores.items():
                relation_types = list(set([r["type"] for r in doc_relations[doc_id]]))
                
                related_docs.append({
                    "doc_id": doc_id,
                    "relevance_score": score,
                    "relations": doc_relations[doc_id],
                    "relation_types": relation_types
                })
            
            return related_docs
            
        except Exception as e:
            logger.error(f"查找相关文档失败: {e}")
            return []
    
    async def _fuse_search_results(
        self, 
        vector_results: List[SearchResult], 
        bm25_results: List[SearchResult], 
        graph_results: List[SearchResult],
        request: SearchRequest
    ) -> List[SearchResult]:
        """融合多种搜索结果"""
        try:
            # 使用字典合并结果，避免重复
            fused_docs = {}
            
            # 处理向量搜索结果
            for result in vector_results:
                doc_key = f"{result.doc_id}_{result.chunk_id or 0}"
                if doc_key not in fused_docs:
                    fused_docs[doc_key] = result
                    fused_docs[doc_key].score = result.score * request.vector_weight
                    fused_docs[doc_key].relevance_type = "hybrid"
                else:
                    fused_docs[doc_key].score += result.score * request.vector_weight
            
            # 处理BM25搜索结果
            for result in bm25_results:
                doc_key = f"{result.doc_id}_0"  # BM25基于文档，不是块
                if doc_key not in fused_docs:
                    fused_docs[doc_key] = result
                    fused_docs[doc_key].score = result.score * request.bm25_weight
                    fused_docs[doc_key].relevance_type = "hybrid"
                else:
                    fused_docs[doc_key].score += result.score * request.bm25_weight
                    # 保留BM25的高亮信息
                    if result.highlight:
                        fused_docs[doc_key].highlight = result.highlight
            
            # 处理图谱搜索结果
            for result in graph_results:
                doc_key = f"{result.doc_id}_0"  # 图谱基于文档
                if doc_key not in fused_docs:
                    fused_docs[doc_key] = result
                    fused_docs[doc_key].score = result.score * request.graph_weight
                    fused_docs[doc_key].relevance_type = "hybrid"
                else:
                    fused_docs[doc_key].score += result.score * request.graph_weight
                    # 保留图谱关系信息
                    if result.relations:
                        fused_docs[doc_key].relations = result.relations
            
            # 转换为列表并排序
            final_results = list(fused_docs.values())
            final_results.sort(key=lambda x: x.score, reverse=True)
            
            return final_results
            
        except Exception as e:
            logger.error(f"结果融合失败: {e}")
            return vector_results + bm25_results + graph_results
    
    async def _get_document_info(self, doc_id: str) -> Dict:
        """获取文档详细信息"""
        try:
            response = await self.es_client.get(
                index=f"{self._index_prefix}_documents",
                id=doc_id
            )
            return response["_source"]
        except Exception:
            return {}
    
    async def get_search_suggestions(self, query: str, limit: int = 5) -> List[str]:
        """获取搜索建议"""
        try:
            # 基于已有内容生成建议
            search_body = {
                "query": {
                    "multi_match": {
                        "query": query,
                        "fields": ["title", "tags"],
                        "type": "phrase_prefix"
                    }
                },
                "size": limit,
                "_source": ["title", "tags"]
            }
            
            response = await self.es_client.search(
                index=f"{self._index_prefix}_documents",
                body=search_body
            )
            
            suggestions = []
            for hit in response["hits"]["hits"]:
                source = hit["_source"]
                title = source.get("title", "")
                tags = source.get("tags", [])
                
                if title and title not in suggestions:
                    suggestions.append(title)
                
                for tag in tags:
                    if tag not in suggestions and query.lower() in tag.lower():
                        suggestions.append(f"#{tag}")
            
            return suggestions[:limit]
            
        except Exception as e:
            logger.error(f"获取搜索建议失败: {e}")
            return []


