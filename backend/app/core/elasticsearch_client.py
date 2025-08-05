"""
Elasticsearch客户端 - 支持混合搜索 (向量 + BM25 + Graph Metadata)
"""

import logging
from typing import Dict, List, Any, Optional
import asyncio

from elasticsearch import AsyncElasticsearch
from elasticsearch.exceptions import NotFoundError, RequestError

from .config import settings, INDEX_NAMES

logger = logging.getLogger(__name__)

class ElasticsearchClient:
    """Elasticsearch异步客户端"""
    
    def __init__(self):
        self.client: Optional[AsyncElasticsearch] = None
        self.indices = INDEX_NAMES
    
    async def initialize(self):
        """初始化Elasticsearch连接"""
        try:
            self.client = AsyncElasticsearch(
                hosts=[settings.ELASTICSEARCH_URL],
                timeout=settings.ELASTICSEARCH_TIMEOUT,
                max_retries=3,
                retry_on_timeout=True
            )
            
            # 测试连接
            await self.ping()
            logger.info(f"✅ 连接到 Elasticsearch: {settings.ELASTICSEARCH_URL}")
            
        except Exception as e:
            logger.error(f"❌ Elasticsearch 连接失败: {e}")
            raise
    
    async def ping(self) -> bool:
        """检查Elasticsearch连接状态"""
        try:
            if self.client:
                return await self.client.ping()
            return False
        except Exception as e:
            logger.error(f"Elasticsearch ping 失败: {e}")
            return False
    
    async def close(self):
        """关闭连接"""
        if self.client:
            await self.client.close()
    
    async def create_indices(self):
        """创建所有必要的索引"""
        mappings = self._get_index_mappings()
        
        for index_name, mapping in mappings.items():
            try:
                if not await self.client.indices.exists(index=index_name):
                    await self.client.indices.create(
                        index=index_name,
                        body=mapping
                    )
                    logger.info(f"✅ 创建索引: {index_name}")
                else:
                    logger.info(f"📋 索引已存在: {index_name}")
                    
            except RequestError as e:
                logger.error(f"❌ 创建索引失败 {index_name}: {e}")
                raise
    
    def _get_index_mappings(self) -> Dict[str, Dict]:
        """获取索引映射配置"""
        return {
            # 文档索引 (BM25搜索)
            self.indices["documents"]: {
                "mappings": {
                    "properties": {
                        "id": {"type": "keyword"},
                        "title": {
                            "type": "text",
                            "analyzer": "standard",
                            "fields": {
                                "keyword": {"type": "keyword"}
                            }
                        },
                        "content": {
                            "type": "text",
                            "analyzer": "standard"
                        },
                        "path": {"type": "keyword"},
                        "created_at": {"type": "date"},
                        "updated_at": {"type": "date"},
                        "tags": {"type": "keyword"},
                        "links": {"type": "keyword"},
                        "word_count": {"type": "integer"},
                        "hash": {"type": "keyword"}
                    }
                },
                "settings": {
                    "number_of_shards": 1,
                    "number_of_replicas": 0,
                    "analysis": {
                        "analyzer": {
                            "chinese_analyzer": {
                                "type": "custom",
                                "tokenizer": "ik_max_word",
                                "filter": ["lowercase", "stop"]
                            }
                        }
                    }
                }
            },
            
            # 向量索引 (语义搜索)
            self.indices["embeddings"]: {
                "mappings": {
                    "properties": {
                        "doc_id": {"type": "keyword"},
                        "chunk_id": {"type": "keyword"},
                        "text": {"type": "text"},
                        "embedding": {
                            "type": "dense_vector",
                            "dims": settings.EMBEDDING_DIMENSION,
                            "index": True,
                            "similarity": "cosine"
                        },
                        "start_pos": {"type": "integer"},
                        "end_pos": {"type": "integer"},
                        "chunk_type": {"type": "keyword"}  # title, content, header
                    }
                },
                "settings": {
                    "number_of_shards": 1,
                    "number_of_replicas": 0
                }
            },
            
            # 图谱元数据索引
            self.indices["graph"]: {
                "mappings": {
                    "properties": {
                        "source_id": {"type": "keyword"},
                        "target_id": {"type": "keyword"},
                        "relation_type": {"type": "keyword"},  # link, tag, folder
                        "weight": {"type": "float"},
                        "context": {"type": "text"},
                        "created_at": {"type": "date"}
                    }
                },
                "settings": {
                    "number_of_shards": 1,
                    "number_of_replicas": 0
                }
            },
            
            # 元数据索引
            self.indices["metadata"]: {
                "mappings": {
                    "properties": {
                        "doc_id": {"type": "keyword"},
                        "frontmatter": {"type": "object"},
                        "hierarchy": {"type": "keyword"},
                        "folder_path": {"type": "keyword"},
                        "file_type": {"type": "keyword"},
                        "language": {"type": "keyword"},
                        "author": {"type": "keyword"},
                        "category": {"type": "keyword"}
                    }
                },
                "settings": {
                    "number_of_shards": 1,
                    "number_of_replicas": 0
                }
            }
        }
    
    async def index_document(self, index: str, doc_id: str, document: Dict[str, Any]):
        """索引单个文档"""
        try:
            response = await self.client.index(
                index=index,
                id=doc_id,
                body=document,
                refresh=True
            )
            return response
        except Exception as e:
            logger.error(f"索引文档失败 {doc_id}: {e}")
            raise
    
    async def bulk_index(self, operations: List[Dict]):
        """批量索引操作"""
        try:
            response = await self.client.bulk(
                body=operations,
                refresh=True
            )
            
            if response.get("errors"):
                logger.warning(f"批量索引有错误: {response}")
            
            return response
        except Exception as e:
            logger.error(f"批量索引失败: {e}")
            raise
    
    async def search(self, index: str, query: Dict) -> Dict:
        """执行搜索查询"""
        try:
            response = await self.client.search(
                index=index,
                body=query
            )
            return response
        except Exception as e:
            logger.error(f"搜索失败 [{index}]: {e}")
            raise
    
    async def hybrid_search(
        self,
        text_query: str,
        embedding: Optional[List[float]] = None,
        filters: Optional[Dict] = None,
        size: int = 10,
        boost_params: Optional[Dict] = None
    ) -> Dict:
        """
        混合搜索：结合BM25、向量相似性和图谱元数据
        """
        if boost_params is None:
            boost_params = {"bm25": 1.0, "vector": 1.0, "graph": 0.5}
        
        # 构建混合查询
        query = {
            "size": size,
            "query": {
                "bool": {
                    "should": []
                }
            }
        }
        
        # BM25查询
        if text_query:
            bm25_query = {
                "multi_match": {
                    "query": text_query,
                    "fields": ["title^2", "content"],
                    "type": "best_fields",
                    "boost": boost_params["bm25"]
                }
            }
            query["query"]["bool"]["should"].append(bm25_query)
        
        # 向量相似性查询  
        if embedding:
            vector_query = {
                "script_score": {
                    "query": {"match_all": {}},
                    "script": {
                        "source": f"cosineSimilarity(params.query_vector, 'embedding') + 1.0",
                        "params": {"query_vector": embedding}
                    },
                    "boost": boost_params["vector"]
                }
            }
            query["query"]["bool"]["should"].append(vector_query)
        
        # 添加过滤条件
        if filters:
            query["query"]["bool"]["filter"] = []
            for field, value in filters.items():
                if isinstance(value, list):
                    query["query"]["bool"]["filter"].append({
                        "terms": {field: value}
                    })
                else:
                    query["query"]["bool"]["filter"].append({
                        "term": {field: value}
                    })
        
        # 执行搜索
        results = {}
        
        # 在文档索引中搜索
        doc_results = await self.search(self.indices["documents"], query)
        
        # 在向量索引中搜索
        if embedding:
            vector_query = {
                "size": size,
                "query": {
                    "script_score": {
                        "query": {"match_all": {}},
                        "script": {
                            "source": "cosineSimilarity(params.query_vector, 'embedding') + 1.0",
                            "params": {"query_vector": embedding}
                        }
                    }
                }
            }
            vector_results = await self.search(self.indices["embeddings"], vector_query)
        else:
            vector_results = {"hits": {"hits": []}}
        
        return {
            "document_results": doc_results,
            "vector_results": vector_results,
            "total_time": doc_results.get("took", 0) + vector_results.get("took", 0)
        }
    
    async def get_document_graph(self, doc_id: str) -> Dict:
        """获取文档的图谱关系"""
        graph_query = {
            "query": {
                "bool": {
                    "should": [
                        {"term": {"source_id": doc_id}},
                        {"term": {"target_id": doc_id}}
                    ]
                }
            },
            "size": 100
        }
        
        return await self.search(self.indices["graph"], graph_query)
    
    async def delete_document(self, doc_id: str):
        """删除文档及其相关数据"""
        try:
            # 删除主文档
            await self.client.delete(
                index=self.indices["documents"],
                id=doc_id,
                ignore=[404]
            )
            
            # 删除向量数据
            await self.client.delete_by_query(
                index=self.indices["embeddings"],
                body={"query": {"term": {"doc_id": doc_id}}}
            )
            
            # 删除图谱关系
            await self.client.delete_by_query(
                index=self.indices["graph"],
                body={
                    "query": {
                        "bool": {
                            "should": [
                                {"term": {"source_id": doc_id}},
                                {"term": {"target_id": doc_id}}
                            ]
                        }
                    }
                }
            )
            
            # 删除元数据
            await self.client.delete(
                index=self.indices["metadata"],
                id=doc_id,
                ignore=[404]
            )
            
            logger.info(f"✅ 删除文档: {doc_id}")
            
        except Exception as e:
            logger.error(f"❌ 删除文档失败 {doc_id}: {e}")
            raise
 