"""
轻量级Elasticsearch客户端包装器
"""

import logging
from elasticsearch import AsyncElasticsearch
from .config import settings

logger = logging.getLogger(__name__)

# 全局客户端实例
_es_client = None

async def get_elasticsearch():
    """获取Elasticsearch客户端实例"""
    global _es_client
    
    if _es_client is None:
        try:
            _es_client = AsyncElasticsearch(
                hosts=[settings.ELASTICSEARCH_URL],
                timeout=settings.ELASTICSEARCH_TIMEOUT,
                max_retries=3,
                retry_on_timeout=True
            )
            logger.info(f"✅ Elasticsearch客户端初始化成功: {settings.ELASTICSEARCH_URL}")
        except Exception as e:
            logger.error(f"❌ Elasticsearch客户端初始化失败: {e}")
            raise
    
    return _es_client

async def close_elasticsearch():
    """关闭Elasticsearch连接"""
    global _es_client
    if _es_client:
        await _es_client.close()
        _es_client = None
        logger.info("Elasticsearch连接已关闭")
