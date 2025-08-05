"""
系统配置管理
"""

import os
from typing import List, Optional
try:
    from pydantic_settings import BaseSettings
except ImportError:
    from pydantic import BaseSettings

class Settings(BaseSettings):
    """应用配置"""
    
    # 基础配置
    APP_NAME: str = "私人大脑系统"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    
    # Elasticsearch配置
    ELASTICSEARCH_URL: str = "http://localhost:9200"
    ELASTICSEARCH_INDEX_PREFIX: str = "brain"
    ELASTICSEARCH_TIMEOUT: int = 30
    
    # LLM配置
    # 千问 (阿里云)
    QWEN_API_KEY: Optional[str] = None
    QWEN_MODEL: str = "qwen-turbo"
    
    # DeepSeek
    DEEPSEEK_API_KEY: Optional[str] = None
    DEEPSEEK_MODEL: str = "deepseek-chat"
    
    # OpenAI
    OPENAI_API_KEY: Optional[str] = None
    OPENAI_MODEL: str = "gpt-4"
    OPENAI_EMBEDDING_MODEL: str = "text-embedding-3-small"
    
    # Anthropic Claude
    ANTHROPIC_API_KEY: Optional[str] = None
    ANTHROPIC_MODEL: str = "claude-3-sonnet-20240229"
    
    # Ollama (本地LLM)
    OLLAMA_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "qwen2.5:7b"
    OLLAMA_EMBEDDING_MODEL: str = "nomic-embed-text"
    
    # 默认使用千问API
    DEFAULT_LLM_PROVIDER: str = "qwen"  # qwen | deepseek | ollama | openai | anthropic
    
    # 向量配置
    EMBEDDING_DIMENSION: int = 384  # sentence-transformers默认维度
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50
    
    # Redis配置 (可选缓存)
    REDIS_URL: str = "redis://localhost:6379/0"
    CACHE_TTL: int = 3600
    
    # 安全配置
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # 文件处理
    MAX_FILE_SIZE: int = 10 * 1024 * 1024  # 10MB
    SUPPORTED_EXTENSIONS: List[str] = [".md", ".txt", ".pdf"]
    
    # 监控和日志
    LOG_LEVEL: str = "INFO"
    ENABLE_METRICS: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True

# 全局配置实例
settings = Settings()

# 索引名称映射
INDEX_NAMES = {
    "documents": f"{settings.ELASTICSEARCH_INDEX_PREFIX}_documents",
    "embeddings": f"{settings.ELASTICSEARCH_INDEX_PREFIX}_embeddings",
    "graph": f"{settings.ELASTICSEARCH_INDEX_PREFIX}_graph",
    "metadata": f"{settings.ELASTICSEARCH_INDEX_PREFIX}_metadata"
}