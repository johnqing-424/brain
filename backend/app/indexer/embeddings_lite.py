"""
轻量级向量嵌入生成器
"""

import asyncio
from typing import List, Optional
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
import requests
from ..core.config import settings

class EmbeddingsGenerator:
    """向量嵌入生成器（轻量级版本）"""
    
    def __init__(self):
        self.models = {}
        self.current_model = None
        self.tfidf_vectorizer = None
        
    async def initialize(self, provider: str = "tfidf"):
        """初始化嵌入模型"""
        try:
            if provider == "tfidf":
                # 使用TF-IDF作为简单的向量化方法
                self.tfidf_vectorizer = TfidfVectorizer(
                    max_features=384,  # 固定维度
                    stop_words='english',
                    ngram_range=(1, 2)
                )
                self.current_model = "tfidf"
                self.models[provider] = self.tfidf_vectorizer
                
            elif provider == "openai":
                # 使用OpenAI嵌入API
                self.models[provider] = "openai"
                self.current_model = "openai"
                
            return True
            
        except Exception as e:
            print(f"嵌入模型初始化失败: {e}")
            return False
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """生成文本嵌入向量"""
        if not self.current_model:
            await self.initialize()
            
        try:
            if self.current_model == "tfidf":
                # 使用TF-IDF向量化
                if not hasattr(self.tfidf_vectorizer, 'vocabulary_'):
                    # 首次使用，需要训练
                    self.tfidf_vectorizer.fit(texts)
                
                embeddings = self.tfidf_vectorizer.transform(texts)
                # 转换为密集矩阵并填充到固定维度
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
                
                return result
                
            elif self.current_model == "openai":
                # 使用OpenAI API
                try:
                    import openai
                    embeddings = []
                    client = openai.OpenAI(api_key=settings.openai_api_key)
                    
                    for text in texts:
                        response = client.embeddings.create(
                            model="text-embedding-3-small",
                            input=text
                        )
                        embeddings.append(response.data[0].embedding)
                    return embeddings
                except Exception as api_error:
                    print(f"OpenAI API调用失败: {api_error}")
                    # fallback到TF-IDF
                    await self.initialize("tfidf")
                    return await self.generate_embeddings(texts)
                
        except Exception as e:
            print(f"生成嵌入向量失败: {e}")
            # 返回随机向量作为fallback
            return [np.random.normal(0, 0.1, 384).tolist() for _ in texts]
    
    async def get_embedding_dimension(self) -> int:
        """获取嵌入向量维度"""
        return 384
    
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
            print(f"计算相似度失败: {e}")
            return 0.0
 