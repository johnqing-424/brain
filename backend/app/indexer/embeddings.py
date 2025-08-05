"""
向量嵌入模块 - 支持多种嵌入模型
"""

import asyncio
import logging
from typing import List, Optional, Dict, Any
from abc import ABC, abstractmethod

import numpy as np
from sentence_transformers import SentenceTransformer
import httpx
import ollama

from ..core.config import settings

logger = logging.getLogger(__name__)

class EmbeddingProvider(ABC):
    """嵌入提供者抽象基类"""
    
    @abstractmethod
    async def embed_text(self, text: str) -> List[float]:
        """生成单个文本的嵌入"""
        pass
    
    @abstractmethod
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成文本嵌入"""
        pass
    
    @property
    @abstractmethod
    def dimension(self) -> int:
        """返回嵌入维度"""
        pass

class SentenceTransformerProvider(EmbeddingProvider):
    """Sentence Transformers本地嵌入提供者"""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        self.model_name = model_name
        self.model = None
        self._dimension = None
    
    async def initialize(self):
        """初始化模型"""
        try:
            # 在异步环境中加载模型
            loop = asyncio.get_event_loop()
            self.model = await loop.run_in_executor(
                None, 
                SentenceTransformer, 
                self.model_name
            )
            
            # 获取嵌入维度
            test_embedding = self.model.encode(["test"])
            self._dimension = len(test_embedding[0])
            
            logger.info(f"✅ SentenceTransformer模型加载成功: {self.model_name}")
            
        except Exception as e:
            logger.error(f"❌ SentenceTransformer初始化失败: {e}")
            raise
    
    async def embed_text(self, text: str) -> List[float]:
        """生成单个文本的嵌入"""
        if not self.model:
            await self.initialize()
        
        loop = asyncio.get_event_loop()
        embedding = await loop.run_in_executor(
            None,
            self.model.encode,
            [text]
        )
        return embedding[0].tolist()
    
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成文本嵌入"""
        if not self.model:
            await self.initialize()
        
        loop = asyncio.get_event_loop()
        embeddings = await loop.run_in_executor(
            None,
            self.model.encode,
            texts
        )
        return [emb.tolist() for emb in embeddings]
    
    @property
    def dimension(self) -> int:
        return self._dimension or 384

class OllamaProvider(EmbeddingProvider):
    """Ollama本地嵌入提供者"""
    
    def __init__(self, model_name: str = None, base_url: str = None):
        self.model_name = model_name or settings.OLLAMA_EMBEDDING_MODEL
        self.base_url = base_url or settings.OLLAMA_URL
        self.client = ollama.AsyncClient(host=self.base_url)
        self._dimension = None
    
    async def initialize(self):
        """初始化并测试连接"""
        try:
            # 测试嵌入生成
            test_embedding = await self.embed_text("test")
            self._dimension = len(test_embedding)
            logger.info(f"✅ Ollama嵌入模型连接成功: {self.model_name}")
            
        except Exception as e:
            logger.error(f"❌ Ollama嵌入模型连接失败: {e}")
            raise
    
    async def embed_text(self, text: str) -> List[float]:
        """生成单个文本的嵌入"""
        try:
            response = await self.client.embeddings(
                model=self.model_name,
                prompt=text
            )
            return response["embedding"]
            
        except Exception as e:
            logger.error(f"Ollama嵌入生成失败: {e}")
            raise
    
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成文本嵌入"""
        embeddings = []
        for text in texts:
            embedding = await self.embed_text(text)
            embeddings.append(embedding)
        return embeddings
    
    @property
    def dimension(self) -> int:
        return self._dimension or 768

class OpenAIProvider(EmbeddingProvider):
    """OpenAI嵌入提供者"""
    
    def __init__(self, api_key: str = None, model_name: str = None):
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.model_name = model_name or settings.OPENAI_EMBEDDING_MODEL
        self.base_url = "https://api.openai.com/v1"
        self._dimension = None
        
        if not self.api_key:
            raise ValueError("OpenAI API密钥未配置")
    
    async def initialize(self):
        """初始化"""
        # 根据模型设置维度
        dimension_map = {
            "text-embedding-3-small": 1536,
            "text-embedding-3-large": 3072,
            "text-embedding-ada-002": 1536
        }
        self._dimension = dimension_map.get(self.model_name, 1536)
        logger.info(f"✅ OpenAI嵌入模型初始化: {self.model_name}")
    
    async def embed_text(self, text: str) -> List[float]:
        """生成单个文本的嵌入"""
        return (await self.embed_batch([text]))[0]
    
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成文本嵌入"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/embeddings",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.model_name,
                        "input": texts
                    },
                    timeout=30
                )
                
                if response.status_code != 200:
                    raise Exception(f"OpenAI API错误: {response.text}")
                
                result = response.json()
                embeddings = [item["embedding"] for item in result["data"]]
                return embeddings
                
        except Exception as e:
            logger.error(f"OpenAI嵌入生成失败: {e}")
            raise
    
    @property
    def dimension(self) -> int:
        return self._dimension or 1536

class EmbeddingManager:
    """嵌入管理器 - 统一接口"""
    
    def __init__(self, provider: str = None):
        self.provider_name = provider or settings.DEFAULT_LLM_PROVIDER
        self.provider: Optional[EmbeddingProvider] = None
    
    async def initialize(self):
        """初始化嵌入提供者"""
        try:
            if self.provider_name == "sentence_transformers":
                self.provider = SentenceTransformerProvider()
            elif self.provider_name == "ollama":
                self.provider = OllamaProvider()
            elif self.provider_name == "openai":
                self.provider = OpenAIProvider()
            else:
                # 默认使用本地模型
                self.provider = SentenceTransformerProvider()
                logger.warning(f"未知嵌入提供者 {self.provider_name}，使用默认SentenceTransformer")
            
            await self.provider.initialize()
            logger.info(f"✅ 嵌入管理器初始化成功: {self.provider_name}")
            
        except Exception as e:
            logger.error(f"❌ 嵌入管理器初始化失败: {e}")
            raise
    
    async def embed_text(self, text: str) -> List[float]:
        """生成文本嵌入"""
        if not self.provider:
            await self.initialize()
        
        # 文本预处理
        processed_text = self._preprocess_text(text)
        return await self.provider.embed_text(processed_text)
    
    async def embed_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成嵌入"""
        if not self.provider:
            await self.initialize()
        
        # 批量预处理
        processed_texts = [self._preprocess_text(text) for text in texts]
        return await self.provider.embed_batch(processed_texts)
    
    def _preprocess_text(self, text: str) -> str:
        """文本预处理"""
        # 移除多余空白
        text = " ".join(text.split())
        
        # 限制长度（大多数模型有token限制）
        max_length = 512  # 保守估计
        if len(text) > max_length:
            text = text[:max_length]
        
        return text
    
    @property
    def dimension(self) -> int:
        """获取嵌入维度"""
        if self.provider:
            return self.provider.dimension
        return settings.EMBEDDING_DIMENSION
    
    async def embed_documents(self, documents: List[Dict]) -> List[Dict]:
        """为文档生成嵌入"""
        results = []
        
        for doc in documents:
            try:
                # 为文档的不同部分生成嵌入
                doc_embeddings = {}
                
                # 标题嵌入
                if doc.get('title'):
                    doc_embeddings['title'] = await self.embed_text(doc['title'])
                
                # 内容嵌入（分块）
                content_chunks = doc.get('content_chunks', [])
                if content_chunks:
                    chunk_texts = [chunk['text'] for chunk in content_chunks]
                    chunk_embeddings = await self.embed_batch(chunk_texts)
                    
                    for i, embedding in enumerate(chunk_embeddings):
                        content_chunks[i]['embedding'] = embedding
                
                # 完整内容嵌入（如果内容不太长）
                content = doc.get('content', '')
                if content and len(content) <= 2000:  # 限制长度
                    doc_embeddings['full_content'] = await self.embed_text(content)
                
                results.append({
                    'doc_id': doc['id'],
                    'embeddings': doc_embeddings,
                    'chunks': content_chunks
                })
                
            except Exception as e:
                logger.error(f"文档嵌入生成失败 {doc.get('id', 'unknown')}: {e}")
                continue
        
        return results
 