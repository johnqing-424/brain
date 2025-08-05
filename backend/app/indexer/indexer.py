"""
索引器核心 - 协调Markdown解析、嵌入生成和ES存储
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional
from pathlib import Path
import json

from .markdown_parser import ObsidianMarkdownParser
from .embeddings import EmbeddingManager
from ..core.elasticsearch_client import ElasticsearchClient
from ..core.config import settings, INDEX_NAMES

logger = logging.getLogger(__name__)

class DocumentIndexer:
    """文档索引器 - 处理从Markdown到ES的完整流程"""
    
    def __init__(self, es_client: ElasticsearchClient, embedding_manager: EmbeddingManager):
        self.es_client = es_client
        self.embedding_manager = embedding_manager
        self.parser = ObsidianMarkdownParser()
        
        # 批处理配置
        self.batch_size = 10
        self.max_retries = 3
    
    async def index_vault(self, vault_path: Path, force_reindex: bool = False) -> Dict[str, Any]:
        """索引整个Obsidian Vault"""
        logger.info(f"🚀 开始索引Vault: {vault_path}")
        
        if not vault_path.exists():
            raise FileNotFoundError(f"Vault路径不存在: {vault_path}")
        
        # 收集所有Markdown文件
        md_files = list(vault_path.rglob("*.md"))
        logger.info(f"发现 {len(md_files)} 个Markdown文件")
        
        if not md_files:
            return {"status": "no_files", "processed": 0, "errors": 0}
        
        # 批量处理文件
        results = {
            "total_files": len(md_files),
            "processed": 0,
            "errors": 0,
            "skipped": 0,
            "error_details": []
        }
        
        # 分批处理
        for i in range(0, len(md_files), self.batch_size):
            batch = md_files[i:i + self.batch_size]
            batch_result = await self._process_batch(batch, force_reindex)
            
            # 累计结果
            results["processed"] += batch_result["processed"]
            results["errors"] += batch_result["errors"]
            results["skipped"] += batch_result["skipped"]
            results["error_details"].extend(batch_result["error_details"])
            
            logger.info(f"批次进度: {i + len(batch)}/{len(md_files)}")
        
        logger.info(f"✅ Vault索引完成: 处理 {results['processed']}, 错误 {results['errors']}, 跳过 {results['skipped']}")
        return results
    
    async def _process_batch(self, files: List[Path], force_reindex: bool) -> Dict[str, Any]:
        """处理一批文件"""
        results = {"processed": 0, "errors": 0, "skipped": 0, "error_details": []}
        
        # 并行解析文件
        parse_tasks = []
        for file_path in files:
            parse_tasks.append(self._parse_single_file(file_path))
        
        parsed_docs = await asyncio.gather(*parse_tasks, return_exceptions=True)
        
        # 过滤有效文档
        valid_docs = []
        for i, result in enumerate(parsed_docs):
            if isinstance(result, Exception):
                results["errors"] += 1
                results["error_details"].append({
                    "file": str(files[i]),
                    "error": str(result)
                })
            elif result is None:
                results["skipped"] += 1
            else:
                valid_docs.append(result)
        
        if not valid_docs:
            return results
        
        # 检查是否需要重新索引
        if not force_reindex:
            valid_docs = await self._filter_unchanged_docs(valid_docs)
        
        if not valid_docs:
            results["skipped"] += len(files) - results["errors"]
            return results
        
        # 生成嵌入
        try:
            embedded_docs = await self._generate_embeddings(valid_docs)
        except Exception as e:
            logger.error(f"批量嵌入生成失败: {e}")
            results["errors"] += len(valid_docs)
            return results
        
        # 索引到Elasticsearch
        try:
            await self._index_to_elasticsearch(embedded_docs)
            results["processed"] += len(embedded_docs)
        except Exception as e:
            logger.error(f"批量ES索引失败: {e}")
            results["errors"] += len(embedded_docs)
        
        return results
    
    async def _parse_single_file(self, file_path: Path) -> Optional[Dict]:
        """解析单个文件"""
        try:
            doc_info = self.parser.parse_file(file_path)
            
            # 提取内容块
            chunks = self.parser.extract_chunks(
                doc_info['content'],
                chunk_size=settings.CHUNK_SIZE,
                chunk_overlap=settings.CHUNK_OVERLAP
            )
            doc_info['content_chunks'] = chunks
            
            # 提取标题结构
            doc_info['headers'] = self.parser.extract_headers(doc_info['content'])
            
            return doc_info
            
        except Exception as e:
            logger.error(f"解析文件失败 {file_path}: {e}")
            raise
    
    async def _filter_unchanged_docs(self, docs: List[Dict]) -> List[Dict]:
        """过滤未变更的文档"""
        changed_docs = []
        
        for doc in docs:
            try:
                # 从ES获取现有文档
                existing = await self.es_client.client.get(
                    index=INDEX_NAMES["documents"],
                    id=doc['id'],
                    ignore=[404]
                )
                
                if existing and existing.get('found'):
                    existing_hash = existing['_source'].get('hash')
                    if existing_hash == doc['file_hash']:
                        continue  # 文档未变更，跳过
                
                changed_docs.append(doc)
                
            except Exception as e:
                logger.warning(f"检查文档变更状态失败 {doc['id']}: {e}")
                changed_docs.append(doc)  # 出错时默认重新索引
        
        return changed_docs
    
    async def _generate_embeddings(self, docs: List[Dict]) -> List[Dict]:
        """为文档生成嵌入"""
        logger.info(f"🔄 生成 {len(docs)} 个文档的嵌入...")
        
        embedded_docs = await self.embedding_manager.embed_documents(docs)
        
        # 合并嵌入结果到原文档
        doc_map = {doc['id']: doc for doc in docs}
        
        for embedded_doc in embedded_docs:
            doc_id = embedded_doc['doc_id']
            if doc_id in doc_map:
                doc_map[doc_id]['embeddings'] = embedded_doc['embeddings']
                doc_map[doc_id]['content_chunks'] = embedded_doc['chunks']
        
        return list(doc_map.values())
    
    async def _index_to_elasticsearch(self, docs: List[Dict]):
        """批量索引到Elasticsearch"""
        logger.info(f"📝 索引 {len(docs)} 个文档到ES...")
        
        operations = []
        
        for doc in docs:
            # 准备文档索引操作
            doc_body = self._prepare_document_body(doc)
            operations.extend([
                {"index": {"_index": INDEX_NAMES["documents"], "_id": doc['id']}},
                doc_body
            ])
            
            # 准备嵌入索引操作
            embedding_ops = self._prepare_embedding_operations(doc)
            operations.extend(embedding_ops)
            
            # 准备图谱关系索引操作
            graph_ops = self._prepare_graph_operations(doc)
            operations.extend(graph_ops)
            
            # 准备元数据索引操作
            metadata_ops = self._prepare_metadata_operations(doc)
            operations.extend(metadata_ops)
        
        # 执行批量索引
        if operations:
            await self.es_client.bulk_index(operations)
    
    def _prepare_document_body(self, doc: Dict) -> Dict:
        """准备文档索引体"""
        return {
            "id": doc['id'],
            "title": doc['title'],
            "content": doc['content'],
            "path": doc['path'],
            "created_at": doc['created_at'],
            "updated_at": doc['updated_at'],
            "tags": doc.get('tags', []),
            "links": doc.get('links', []),
            "word_count": doc['word_count'],
            "hash": doc['file_hash']
        }
    
    def _prepare_embedding_operations(self, doc: Dict) -> List[Dict]:
        """准备嵌入索引操作"""
        operations = []
        doc_id = doc['id']
        
        # 索引内容块嵌入
        for chunk in doc.get('content_chunks', []):
            if 'embedding' in chunk:
                operations.extend([
                    {"index": {"_index": INDEX_NAMES["embeddings"], "_id": f"{doc_id}_chunk_{chunk['chunk_id']}"}},
                    {
                        "doc_id": doc_id,
                        "chunk_id": f"{doc_id}_chunk_{chunk['chunk_id']}",
                        "text": chunk['text'],
                        "embedding": chunk['embedding'],
                        "start_pos": chunk['start_pos'],
                        "end_pos": chunk['end_pos'],
                        "chunk_type": chunk['chunk_type']
                    }
                ])
        
        # 索引标题嵌入
        if doc.get('embeddings', {}).get('title'):
            operations.extend([
                {"index": {"_index": INDEX_NAMES["embeddings"], "_id": f"{doc_id}_title"}},
                {
                    "doc_id": doc_id,
                    "chunk_id": f"{doc_id}_title",
                    "text": doc['title'],
                    "embedding": doc['embeddings']['title'],
                    "start_pos": 0,
                    "end_pos": len(doc['title']),
                    "chunk_type": "title"
                }
            ])
        
        return operations
    
    def _prepare_graph_operations(self, doc: Dict) -> List[Dict]:
        """准备图谱关系索引操作"""
        operations = []
        
        relations = self.parser.extract_graph_relations(doc)
        
        for relation in relations:
            relation_id = f"{relation['source_id']}_{relation['target_id']}_{relation['relation_type']}"
            operations.extend([
                {"index": {"_index": INDEX_NAMES["graph"], "_id": relation_id}},
                relation
            ])
        
        return operations
    
    def _prepare_metadata_operations(self, doc: Dict) -> List[Dict]:
        """准备元数据索引操作"""
        return [
            {"index": {"_index": INDEX_NAMES["metadata"], "_id": doc['id']}},
            {
                "doc_id": doc['id'],
                "frontmatter": doc.get('frontmatter', {}),
                "hierarchy": doc.get('hierarchy', []),
                "folder_path": doc.get('folder_path', ''),
                "file_type": "markdown",
                "language": "zh",  # 可以通过内容检测
                "headers": doc.get('headers', [])
            }
        ]
    
    async def index_single_file(self, file_path: Path) -> Dict[str, Any]:
        """索引单个文件"""
        try:
            # 解析文件
            doc_info = await self._parse_single_file(file_path)
            if not doc_info:
                return {"status": "skipped", "reason": "parse_failed"}
            
            # 生成嵌入
            embedded_docs = await self._generate_embeddings([doc_info])
            if not embedded_docs:
                return {"status": "error", "reason": "embedding_failed"}
            
            # 索引到ES
            await self._index_to_elasticsearch(embedded_docs)
            
            return {
                "status": "success",
                "doc_id": doc_info['id'],
                "title": doc_info['title']
            }
            
        except Exception as e:
            logger.error(f"索引单文件失败 {file_path}: {e}")
            return {"status": "error", "reason": str(e)}
    
    async def delete_document(self, doc_id: str) -> Dict[str, Any]:
        """删除文档及其相关数据"""
        try:
            await self.es_client.delete_document(doc_id)
            return {"status": "success", "doc_id": doc_id}
        except Exception as e:
            logger.error(f"删除文档失败 {doc_id}: {e}")
            return {"status": "error", "reason": str(e)}
 