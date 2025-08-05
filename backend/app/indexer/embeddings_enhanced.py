"""
增强版向量嵌入生成器 - 支持Sentence Transformers
"""

import asyncio
import logging
from typing import List, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
import os
import pickle
from pathlib import Path

from ..core.config import settings

logger = logging.getLogger(__name__)

class EnhancedEmbeddingsGenerator:
    """增强版向量嵌入生成器"""
    
    def __init__(self):
        self.models = {}
        self.current_model = None
        self.tfidf_vectorizer = None
        self.sentence_transformer = None
        self._cache_dir = Path("./cache/embeddings")
        self._cache_dir.mkdir(parents=True, exist_ok=True)
        
    async def initialize(self, provider: str = "sentence_transformers"):
        """初始化嵌入模型"""
        try:
            if provider == "sentence_transformers":
                # 使用Sentence Transformers
                try:
                    from sentence_transformers import SentenceTransformer
                    
                    # 使用多语言优化的模型
                    model_name = "all-MiniLM-L6-v2"
                    logger.info(f"正在加载Sentence Transformer模型: {model_name}")
                    
                    # 加载模型
                    self.sentence_transformer = SentenceTransformer(model_name)
                    self.current_model = "sentence_transformers"
                    self.models[provider] = self.sentence_transformer
                    
                    logger.info("✅ Sentence Transformers模型加载成功")
                    
                except ImportError as e:
                    logger.warning(f"Sentence Transformers不可用，降级到TF-IDF: {e}")
                    await self._fallback_to_tfidf()
                except Exception as e:
                    logger.error(f"Sentence Transformers加载失败，降级到TF-IDF: {e}")
                    await self._fallback_to_tfidf()
                    
            elif provider == "tfidf":
                await self._fallback_to_tfidf()
                
            elif provider == "openai":
                # 使用OpenAI嵌入API
                if hasattr(settings, 'OPENAI_API_KEY') and settings.OPENAI_API_KEY:
                    self.models[provider] = "openai"
                    self.current_model = "openai"
                    logger.info("✅ OpenAI嵌入API已配置")
                else:
                    logger.warning("OpenAI API密钥未配置，降级到TF-IDF")
                    await self._fallback_to_tfidf()
                    
            return True
            
        except Exception as e:
            logger.error(f"嵌入模型初始化失败: {e}")
            await self._fallback_to_tfidf()
            return False
    
    async def _fallback_to_tfidf(self):
        """降级到TF-IDF"""
        self.tfidf_vectorizer = TfidfVectorizer(
            max_features=384,  # 固定维度
            stop_words=None,   # 保留中文停用词处理
            ngram_range=(1, 2),
            min_df=1,
            max_df=0.95
        )
        self.current_model = "tfidf"
        self.models["tfidf"] = self.tfidf_vectorizer
        logger.info("✅ TF-IDF向量化器已初始化")
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """生成文本嵌入向量"""
        if not self.current_model:
            await self.initialize()
            
        try:
            if self.current_model == "sentence_transformers":
                return await self._generate_sentence_transformer_embeddings(texts)
            elif self.current_model == "tfidf":
                return await self._generate_tfidf_embeddings(texts)
            elif self.current_model == "openai":
                return await self._generate_openai_embeddings(texts)
                
        except Exception as e:
            logger.error(f"生成嵌入向量失败: {e}")
            # 降级到TF-IDF
            logger.info("降级到TF-IDF生成嵌入向量")
            await self._fallback_to_tfidf()
            return await self._generate_tfidf_embeddings(texts)
    
    async def _generate_sentence_transformer_embeddings(self, texts: List[str]) -> List[List[float]]:
        """使用Sentence Transformers生成嵌入"""
        try:
            # 检查缓存
            cached_embeddings = await self._load_cached_embeddings(texts)
            if cached_embeddings:
                return cached_embeddings
            
            # 生成新的嵌入
            logger.info(f"使用Sentence Transformers生成 {len(texts)} 个文本的嵌入向量")
            
            # 异步处理，避免阻塞
            loop = asyncio.get_event_loop()
            embeddings = await loop.run_in_executor(
                None, self.sentence_transformer.encode, texts
            )
            
            # 转换为列表格式
            result = embeddings.tolist()
            
            # 缓存结果
            await self._cache_embeddings(texts, result)
            
            logger.info(f"✅ 成功生成 {len(result)} 个嵌入向量，维度: {len(result[0])}")
            return result
            
        except Exception as e:
            logger.error(f"Sentence Transformers嵌入生成失败: {e}")
            raise
    
    async def _generate_tfidf_embeddings(self, texts: List[str]) -> List[List[float]]:
        """使用TF-IDF生成嵌入"""
        try:
            if not hasattr(self.tfidf_vectorizer, 'vocabulary_'):
                # 首次使用，需要训练
                self.tfidf_vectorizer.fit(texts)
            
            embeddings = self.tfidf_vectorizer.transform(texts)
            dense_embeddings = embeddings.toarray()
            
            # 确保所有向量都是384维
            result = []
            for embedding in dense_embeddings:
                if len(embedding) < 384:
                    # 用零填充到384维
                    padded = np.zeros(384)
                    padded[:len(embedding)] = embedding
                    result.append(padded.tolist())
                else:
                    result.append(embedding[:384].tolist())
            
            logger.info(f"✅ TF-IDF生成 {len(result)} 个嵌入向量")
            return result
            
        except Exception as e:
            logger.error(f"TF-IDF嵌入生成失败: {e}")
            # 返回随机向量作为最后的fallback
            return [np.random.normal(0, 0.1, 384).tolist() for _ in texts]
    
    async def _generate_openai_embeddings(self, texts: List[str]) -> List[List[float]]:
        """使用OpenAI API生成嵌入"""
        try:
            import openai
            
            embeddings = []
            client = openai.OpenAI(api_key=settings.OPENAI_API_KEY)
            
            for text in texts:
                response = client.embeddings.create(
                    model=settings.OPENAI_EMBEDDING_MODEL,
                    input=text
                )
                embeddings.append(response.data[0].embedding)
            
            logger.info(f"✅ OpenAI生成 {len(embeddings)} 个嵌入向量")
            return embeddings
            
        except Exception as e:
            logger.error(f"OpenAI嵌入生成失败: {e}")
            raise
    
    async def _load_cached_embeddings(self, texts: List[str]) -> Optional[List[List[float]]]:
        """加载缓存的嵌入向量"""
        try:
            cache_key = self._generate_cache_key(texts)
            cache_file = self._cache_dir / f"{cache_key}.pkl"
            
            if cache_file.exists():
                with open(cache_file, 'rb') as f:
                    cached_data = pickle.load(f)
                    
                # 验证缓存数据
                if len(cached_data) == len(texts):
                    logger.info(f"✅ 从缓存加载 {len(texts)} 个嵌入向量")
                    return cached_data
                    
        except Exception as e:
            logger.warning(f"加载缓存失败: {e}")
        
        return None
    
    async def _cache_embeddings(self, texts: List[str], embeddings: List[List[float]]):
        """缓存嵌入向量"""
        try:
            cache_key = self._generate_cache_key(texts)
            cache_file = self._cache_dir / f"{cache_key}.pkl"
            
            with open(cache_file, 'wb') as f:
                pickle.dump(embeddings, f)
                
            logger.debug(f"✅ 嵌入向量已缓存: {cache_file}")
            
        except Exception as e:
            logger.warning(f"缓存嵌入向量失败: {e}")
    
    def _generate_cache_key(self, texts: List[str]) -> str:
        """生成缓存键"""
        import hashlib
        
        # 结合模型名称和文本内容生成缓存键
        content = f"{self.current_model}:{':'.join(texts[:5])}"  # 只用前5个文本避免键过长
        return hashlib.md5(content.encode()).hexdigest()
    
    async def get_embedding_dimension(self) -> int:
        """获取嵌入向量维度"""
        if self.current_model == "sentence_transformers" and self.sentence_transformer:
            return self.sentence_transformer.get_sentence_embedding_dimension()
        elif self.current_model == "openai":
            return 1536  # OpenAI text-embedding-3-small的维度
        else:
            return 384  # TF-IDF默认维度
    
    async def get_similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """计算两个嵌入向量的余弦相似度"""
        try:
            vec1 = np.array(embedding1)
            vec2 = np.array(embedding2)
            
            # 计算余弦相似度
            dot_product = np.dot(vec1, vec2)
            norm1 = np.linalg.norm(vec1)
            norm2 = np.linalg.norm(vec2)
            
            if norm1 == 0 or norm2 == 0:
                return 0.0
            
            similarity = dot_product / (norm1 * norm2)
            return float(similarity)
            
        except Exception as e:
            logger.error(f"计算相似度失败: {e}")
            return 0.0
    
    def get_model_info(self) -> dict:
        """获取当前模型信息"""
        return {
            "current_model": self.current_model,
            "available_models": list(self.models.keys()),
            "dimension": asyncio.create_task(self.get_embedding_dimension()).result() if hasattr(asyncio, 'current_task') else 384,
            "cache_dir": str(self._cache_dir)
        }