"""
完整版API路由 - 集成在线LLM和完整功能
"""

import asyncio
import logging
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from pathlib import Path
import aiofiles

from ..core.config import settings
from ..core.elasticsearch_lite import get_elasticsearch
from ..llm.providers_enhanced import llm_manager
logger = logging.getLogger(__name__)
router = APIRouter()

# 请求/响应模型
class ChatMessage(BaseModel):
    role: str  # user, assistant, system
    content: str

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    provider: Optional[str] = None
    temperature: float = 0.7
    max_tokens: int = 2000

class ChatResponse(BaseModel):
    message: str
    provider: str
    usage: Dict[str, Any] = {}

class QueryRequest(BaseModel):
    question: str
    provider: Optional[str] = None
    max_results: int = 5
    use_rag: bool = True

class QueryResponse(BaseModel):
    question: str
    answer: str
    sources: List[Dict[str, Any]] = []
    provider: str
    reasoning_steps: List[str] = []

class IndexRequest(BaseModel):
    vault_path: str
    force_reindex: bool = False

class SearchRequest(BaseModel):
    query: str
    size: int = 10
    filters: Optional[Dict[str, Any]] = None

class LLMProvidersResponse(BaseModel):
    available_providers: List[str]
    default_provider: str
    total_providers: int

# 全局组件初始化将在启动时进行

@router.on_event("startup")
async def startup_event():
    """启动时初始化组件"""
    try:        
        # LLM管理器已在导入时自动初始化
        provider_info = llm_manager.get_provider_info()
        logger.info(f"✅ LLM提供者初始化: {provider_info['available_providers']}")
        logger.info(f"✅ 默认提供者: {provider_info['default_provider']}")
        logger.info("✅ 增强版API组件初始化完成")
        
    except Exception as e:
        logger.error(f"组件初始化失败: {e}")

@router.get("/api/v1/llm/providers", response_model=LLMProvidersResponse)
async def get_llm_providers():
    """获取可用的LLM提供者"""
    try:
        info = llm_manager.get_provider_info()
        return LLMProvidersResponse(**info)
    except Exception as e:
        logger.error(f"获取LLM提供者失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/chat", response_model=ChatResponse)
async def chat_completion(request: ChatRequest):
    """LLM聊天对话"""
    try:
        # 转换消息格式
        messages = [{"role": msg.role, "content": msg.content} for msg in request.messages]
        
        # 调用LLM
        response_text = await llm_manager.chat_completion(
            messages=messages,
            provider=request.provider,
            temperature=request.temperature,
            max_tokens=request.max_tokens
        )
        
        # 获取使用的提供者
        provider_name = request.provider or llm_manager.default_provider
        
        return ChatResponse(
            message=response_text,
            provider=provider_name,
            usage={"tokens": len(response_text.split())}  # 简单的token估算
        )
        
    except Exception as e:
        logger.error(f"聊天对话失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/query", response_model=QueryResponse)
async def query_brain(request: QueryRequest):
    """智能查询 - RAG + LLM推理"""
    try:
        reasoning_steps = []
        sources = []
        
        reasoning_steps.append("1. 解析用户问题")
        
        if request.use_rag:
            reasoning_steps.append("2. 执行知识库检索")
            # TODO: 实现完整的RAG检索
            # 这里可以集成向量搜索和BM25搜索
            sources = []  # 暂时为空，待实现
        
        reasoning_steps.append("3. 构建LLM提示")
        
        # 构建系统提示
        system_prompt = """你是一个智能知识助手，专门帮助用户管理和查询个人知识库。

你的任务是：
1. 理解用户的问题
2. 基于提供的知识库内容给出准确、有用的回答
3. 如果知识库中没有相关信息，诚实地说明
4. 用简洁、清晰的语言回答

请用中文回答。"""

        # 构建对话消息
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": request.question}
        ]
        
        reasoning_steps.append("4. 调用LLM生成回答")
        
        # 调用LLM
        answer = await llm_manager.chat_completion(
            messages=messages,
            provider=request.provider,
            temperature=0.7,
            max_tokens=1000
        )
        
        reasoning_steps.append("5. 整理和返回结果")
        
        provider_name = request.provider or llm_manager.default_provider
        
        return QueryResponse(
            question=request.question,
            answer=answer,
            sources=sources,
            provider=provider_name,
            reasoning_steps=reasoning_steps
        )
        
    except Exception as e:
        logger.error(f"智能查询失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/search")
async def search_documents(request: SearchRequest):
    """搜索文档（基础版本）"""
    try:
        # TODO: 实现完整的Elasticsearch搜索
        return {
            "query": request.query,
            "total_results": 0,
            "results": [],
            "message": "搜索功能正在开发中，将在后续版本提供"
        }
        
    except Exception as e:
        logger.error(f"搜索失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/index")
async def index_vault(request: IndexRequest, background_tasks: BackgroundTasks):
    """索引Obsidian vault（基础版本）"""
    try:
        vault_path = Path(request.vault_path)
        if not vault_path.exists():
            raise HTTPException(status_code=404, detail="Vault路径不存在")
        
        # TODO: 实现完整的索引功能
        return {
            "message": "索引功能正在开发中",
            "vault_path": str(vault_path),
            "status": "in_development"
        }
        
    except Exception as e:
        logger.error(f"索引请求失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/test/llm")
async def test_llm_providers():
    """测试所有可用的LLM提供者"""
    try:
        results = {}
        test_message = "你好！请简单介绍一下你的能力。"
        
        for provider_name in llm_manager.list_providers():
            try:
                messages = [{"role": "user", "content": test_message}]
                response = await llm_manager.chat_completion(
                    messages=messages,
                    provider=provider_name
                )
                results[provider_name] = {
                    "status": "✅ 成功",
                    "response": response[:100] + "..." if len(response) > 100 else response,
                    "error": None
                }
            except Exception as e:
                results[provider_name] = {
                    "status": "❌ 失败",
                    "response": None,
                    "error": str(e)
                }
        
        return {
            "test_message": test_message,
            "results": results,
            "summary": {
                "total_providers": len(results),
                "successful": len([r for r in results.values() if "成功" in r["status"]]),
                "failed": len([r for r in results.values() if "失败" in r["status"]])
            }
        }
        
    except Exception as e:
        logger.error(f"LLM提供者测试失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/stats")
async def get_stats():
    """获取系统统计信息"""
    try:
        # LLM提供者信息
        llm_info = llm_manager.get_provider_info()
        
        # TODO: 添加Elasticsearch统计
        
        return {
            "llm_providers": llm_info,
            "total_documents": 0,  # 待实现
            "total_embeddings": 0,  # 待实现
            "status": "enhanced_version",
            "features": [
                "在线LLM API支持",
                "千问API集成",
                "DeepSeek API集成", 
                "多Provider管理",
                "智能聊天对话",
                "RAG查询框架"
            ]
        }
        
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))