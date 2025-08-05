"""
文档索引器 - 完整的Markdown索引和向量化管道
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path
import hashlib
from datetime import datetime
import json

from .markdown_parser import ObsidianMarkdownParser
from .embeddings_enhanced import EnhancedEmbeddingsGenerator
from ..core.elasticsearch_lite import get_elasticsearch

logger = logging.getLogger(__name__)

class DocumentIndexer:
    """文档索引器 - 处理Markdown文档的完整索引流程"""
    
    def __init__(self):
        self.markdown_parser = ObsidianMarkdownParser()
        self.embeddings_generator = EnhancedEmbeddingsGenerator()
        self.es_client = None
        self._index_prefix = "brain"
        
    async def initialize(self):
        """初始化索引器"""
        try:
            # 初始化ES客户端
            self.es_client = await get_elasticsearch()
            
            # 初始化嵌入生成器
            await self.embeddings_generator.initialize("sentence_transformers")
            
            # 确保索引存在
            await self._ensure_indices_exist()
            
            logger.info("✅ 文档索引器初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"文档索引器初始化失败: {e}")
            return False
    
    async def index_vault(self, vault_path: str, force_reindex: bool = False) -> Dict[str, Any]:
        """索引整个Obsidian vault"""
        try:
            vault = Path(vault_path)
            if not vault.exists():
                raise ValueError(f"Vault路径不存在: {vault_path}")
            
            # 统计信息
            stats = {
                "total_files": 0,
                "processed_files": 0,
                "skipped_files": 0,
                "error_files": 0,
                "total_chunks": 0,
                "total_embeddings": 0,
                "total_links": 0,
                "processing_time": 0
            }
            
            start_time = datetime.now()
            
            # 查找所有Markdown文件
            md_files = list(vault.glob("**/*.md"))
            stats["total_files"] = len(md_files)
            
            logger.info(f"开始索引Vault: {vault_path}")
            logger.info(f"找到 {len(md_files)} 个Markdown文件")
            
            # 如果强制重建索引，清除现有数据
            if force_reindex:
                await self._clear_indices()
                logger.info("已清除现有索引数据")
            
            # 批量处理文件
            for i, md_file in enumerate(md_files):
                try:
                    logger.info(f"处理文件 ({i+1}/{len(md_files)}): {md_file.name}")
                    
                    # 检查文件是否需要重新索引
                    if not force_reindex and await self._is_file_indexed(md_file):
                        stats["skipped_files"] += 1
                        logger.debug(f"跳过已索引文件: {md_file}")
                        continue
                    
                    # 处理单个文件
                    file_stats = await self._index_single_file(md_file)
                    
                    stats["processed_files"] += 1
                    stats["total_chunks"] += file_stats.get("chunks", 0)
                    stats["total_embeddings"] += file_stats.get("embeddings", 0)
                    stats["total_links"] += file_stats.get("links", 0)
                    
                except Exception as e:
                    logger.error(f"处理文件失败 {md_file}: {e}")
                    stats["error_files"] += 1
            
            # 计算处理时间
            end_time = datetime.now()
            stats["processing_time"] = (end_time - start_time).total_seconds()
            
            logger.info(f"✅ Vault索引完成: {stats}")
            return stats
            
        except Exception as e:
            logger.error(f"Vault索引失败: {e}")
            raise
    
    async def _index_single_file(self, file_path: Path) -> Dict[str, Any]:
        """索引单个Markdown文件"""
        try:
            # 解析Markdown文件
            doc_data = self.markdown_parser.parse_file(file_path)
            
            # 生成文档块
            chunks = await self._create_document_chunks(doc_data)
            
            # 生成嵌入向量
            embeddings = []
            if chunks:
                chunk_texts = [chunk["content"] for chunk in chunks]
                embeddings = await self.embeddings_generator.generate_embeddings(chunk_texts)
            
            # 索引文档主体
            await self._index_document(doc_data)
            
            # 索引文档块和嵌入
            await self._index_chunks_and_embeddings(doc_data["id"], chunks, embeddings)
            
            # 索引图谱关系
            await self._index_graph_relationships(doc_data)
            
            return {
                "chunks": len(chunks),
                "embeddings": len(embeddings),
                "links": len(doc_data.get("wikilinks", []))
            }
            
        except Exception as e:
            logger.error(f"索引文件失败 {file_path}: {e}")
            raise
    
    async def _create_document_chunks(self, doc_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """创建文档块"""
        try:
            content = doc_data.get("content", "")
            if not content.strip():
                return []
            
            # 简单的段落分块策略
            paragraphs = content.split("\n\n")
            chunks = []
            
            current_chunk = ""
            chunk_size = 512  # 字符数
            overlap = 50      # 重叠字符数
            
            for paragraph in paragraphs:
                paragraph = paragraph.strip()
                if not paragraph:
                    continue
                    
                # 如果当前块加上新段落不超过限制，则添加
                if len(current_chunk) + len(paragraph) + 2 <= chunk_size:
                    current_chunk += "\n\n" + paragraph if current_chunk else paragraph
                else:
                    # 保存当前块
                    if current_chunk:
                        chunks.append({
                            "id": len(chunks),
                            "content": current_chunk.strip(),
                            "start_pos": 0,  # TODO: 计算精确位置
                            "end_pos": len(current_chunk),
                            "metadata": {
                                "type": "paragraph_chunk",
                                "length": len(current_chunk)
                            }
                        })
                    
                    # 开始新块，包含重叠部分
                    if len(current_chunk) > overlap:
                        overlap_text = current_chunk[-overlap:]
                        current_chunk = overlap_text + "\n\n" + paragraph
                    else:
                        current_chunk = paragraph
            
            # 保存最后一块
            if current_chunk:
                chunks.append({
                    "id": len(chunks),
                    "content": current_chunk.strip(),
                    "start_pos": 0,
                    "end_pos": len(current_chunk),
                    "metadata": {
                        "type": "paragraph_chunk",
                        "length": len(current_chunk)
                    }
                })
            
            logger.debug(f"文档分块完成，共生成 {len(chunks)} 个块")
            return chunks
            
        except Exception as e:
            logger.error(f"文档分块失败: {e}")
            return []
    
    async def _index_document(self, doc_data: Dict[str, Any]):
        """索引文档主体到Elasticsearch"""
        try:
            doc_body = {
                "title": doc_data.get("title", ""),
                "content": doc_data.get("content", ""),
                "raw_content": doc_data.get("raw_content", ""),
                "path": doc_data.get("path", ""),
                "file_hash": doc_data.get("file_hash", ""),
                "created_at": doc_data.get("created_at"),
                "updated_at": doc_data.get("updated_at"),
                "word_count": doc_data.get("word_count", 0),
                "tags": doc_data.get("tags", []),
                "frontmatter": doc_data.get("frontmatter", {}),
                "indexed_at": datetime.now().isoformat()
            }
            
            await self.es_client.index(
                index=f"{self._index_prefix}_documents",
                id=doc_data["id"],
                body=doc_body
            )
            
            logger.debug(f"文档已索引: {doc_data['id']}")
            
        except Exception as e:
            logger.error(f"索引文档失败: {e}")
            raise
    
    async def _index_chunks_and_embeddings(self, doc_id: str, chunks: List[Dict], embeddings: List[List[float]]):
        """索引文档块和嵌入向量"""
        try:
            for i, (chunk, embedding) in enumerate(zip(chunks, embeddings)):
                chunk_body = {
                    "doc_id": doc_id,
                    "chunk_id": chunk["id"],
                    "content": chunk["content"],
                    "start_pos": chunk.get("start_pos", 0),
                    "end_pos": chunk.get("end_pos", 0),
                    "vector": embedding,
                    "metadata": chunk.get("metadata", {}),
                    "indexed_at": datetime.now().isoformat()
                }
                
                await self.es_client.index(
                    index=f"{self._index_prefix}_embeddings",
                    id=f"{doc_id}_{chunk['id']}",
                    body=chunk_body
                )
            
            logger.debug(f"已索引 {len(chunks)} 个文档块和嵌入向量")
            
        except Exception as e:
            logger.error(f"索引块和嵌入失败: {e}")
            raise
    
    async def _index_graph_relationships(self, doc_data: Dict[str, Any]):
        """索引图谱关系"""
        try:
            doc_id = doc_data["id"]
            
            # 索引双向链接
            for link in doc_data.get("wikilinks", []):
                relationship = {
                    "source_doc": doc_id,
                    "target_doc": link.get("target", ""),
                    "link_text": link.get("text", ""),
                    "link_type": "wikilink",
                    "weight": 1.0,
                    "metadata": {
                        "source_path": doc_data.get("path", ""),
                        "context": link.get("context", "")
                    },
                    "indexed_at": datetime.now().isoformat()
                }
                
                await self.es_client.index(
                    index=f"{self._index_prefix}_graph",
                    body=relationship
                )
            
            # 索引标签关系
            for tag in doc_data.get("tags", []):
                relationship = {
                    "source_doc": doc_id,
                    "target_tag": tag,
                    "link_type": "tag",
                    "weight": 1.0,
                    "metadata": {
                        "source_path": doc_data.get("path", "")
                    },
                    "indexed_at": datetime.now().isoformat()
                }
                
                await self.es_client.index(
                    index=f"{self._index_prefix}_graph",
                    body=relationship
                )
            
            logger.debug(f"已索引图谱关系: {len(doc_data.get('wikilinks', []))} 个链接, {len(doc_data.get('tags', []))} 个标签")
            
        except Exception as e:
            logger.error(f"索引图谱关系失败: {e}")
            raise
    
    async def _ensure_indices_exist(self):
        """确保必要的Elasticsearch索引存在"""
        try:
            indices = {
                f"{self._index_prefix}_documents": {
                    "mappings": {
                        "properties": {
                            "title": {"type": "text", "analyzer": "standard"},
                            "content": {"type": "text", "analyzer": "standard"},
                            "raw_content": {"type": "text", "index": False},
                            "path": {"type": "keyword"},
                            "file_hash": {"type": "keyword"},
                            "created_at": {"type": "date"},
                            "updated_at": {"type": "date"},
                            "indexed_at": {"type": "date"},
                            "word_count": {"type": "integer"},
                            "tags": {"type": "keyword"},
                            "frontmatter": {"type": "object"}
                        }
                    }
                },
                f"{self._index_prefix}_embeddings": {
                    "mappings": {
                        "properties": {
                            "doc_id": {"type": "keyword"},
                            "chunk_id": {"type": "integer"},
                            "content": {"type": "text", "analyzer": "standard"},
                            "start_pos": {"type": "integer"},
                            "end_pos": {"type": "integer"},
                            "vector": {"type": "dense_vector", "dims": 384},
                            "metadata": {"type": "object"},
                            "indexed_at": {"type": "date"}
                        }
                    }
                },
                f"{self._index_prefix}_graph": {
                    "mappings": {
                        "properties": {
                            "source_doc": {"type": "keyword"},
                            "target_doc": {"type": "keyword"},
                            "target_tag": {"type": "keyword"},
                            "link_text": {"type": "text"},
                            "link_type": {"type": "keyword"},
                            "weight": {"type": "float"},
                            "metadata": {"type": "object"},
                            "indexed_at": {"type": "date"}
                        }
                    }
                }
            }
            
            for index_name, mapping in indices.items():
                try:
                    exists = await self.es_client.indices.exists(index=index_name)
                    if not exists:
                        await self.es_client.indices.create(index=index_name, body=mapping)
                        logger.info(f"✅ 创建索引: {index_name}")
                    else:
                        logger.debug(f"索引已存在: {index_name}")
                except Exception as e:
                    logger.error(f"创建索引失败 {index_name}: {e}")
                    
        except Exception as e:
            logger.error(f"确保索引存在失败: {e}")
            raise
    
    async def _clear_indices(self):
        """清除所有索引数据"""
        try:
            indices = [
                f"{self._index_prefix}_documents",
                f"{self._index_prefix}_embeddings", 
                f"{self._index_prefix}_graph"
            ]
            
            for index in indices:
                try:
                    exists = await self.es_client.indices.exists(index=index)
                    if exists:
                        await self.es_client.indices.delete(index=index)
                        logger.info(f"已删除索引: {index}")
                except Exception as e:
                    logger.warning(f"删除索引失败 {index}: {e}")
                    
        except Exception as e:
            logger.error(f"清除索引失败: {e}")
    
    async def _is_file_indexed(self, file_path: Path) -> bool:
        """检查文件是否已被索引且是最新的"""
        try:
            # 计算文件哈希
            current_hash = self._calculate_file_hash(file_path)
            
            # 查询ES中的文档
            doc_id = self._generate_doc_id(file_path)
            
            result = await self.es_client.get(
                index=f"{self._index_prefix}_documents",
                id=doc_id
            )
            
            stored_hash = result["_source"].get("file_hash", "")
            return stored_hash == current_hash
            
        except Exception:
            # 如果查询失败，说明文档不存在，需要索引
            return False
    
    def _calculate_file_hash(self, file_path: Path) -> str:
        """计算文件哈希值"""
        try:
            with open(file_path, 'rb') as f:
                content = f.read()
                return hashlib.md5(content).hexdigest()
        except Exception as e:
            logger.error(f"计算文件哈希失败 {file_path}: {e}")
            return ""
    
    def _generate_doc_id(self, file_path: Path) -> str:
        """生成文档ID"""
        # 使用文件路径的哈希作为ID
        path_str = str(file_path.resolve())
        return hashlib.md5(path_str.encode()).hexdigest()
    
    async def get_indexing_stats(self) -> Dict[str, Any]:
        """获取索引统计信息"""
        try:
            stats = {}
            
            indices = [
                f"{self._index_prefix}_documents",
                f"{self._index_prefix}_embeddings",
                f"{self._index_prefix}_graph"
            ]
            
            for index in indices:
                try:
                    result = await self.es_client.count(index=index)
                    stats[index] = result["count"]
                except Exception:
                    stats[index] = 0
            
            return {
                "total_documents": stats.get(f"{self._index_prefix}_documents", 0),
                "total_embeddings": stats.get(f"{self._index_prefix}_embeddings", 0),
                "total_relationships": stats.get(f"{self._index_prefix}_graph", 0),
                "indices": stats
            }
            
        except Exception as e:
            logger.error(f"获取索引统计失败: {e}")
            return {
                "total_documents": 0,
                "total_embeddings": 0,
                "total_relationships": 0,
                "error": str(e)
            }