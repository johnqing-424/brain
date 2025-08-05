"""
完整增强版API路由 - 集成Sentence Transformers嵌入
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
from ..indexer.embeddings_enhanced import EnhancedEmbeddingsGenerator
from ..indexer.document_indexer import DocumentIndexer
from ..retriever.hybrid_retriever import HybridRetriever, SearchRequest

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

class EmbeddingRequest(BaseModel):
    texts: List[str]
    provider: Optional[str] = None

class EmbeddingResponse(BaseModel):
    embeddings: List[List[float]]
    dimension: int
    provider: str
    total_texts: int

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

class LLMProvidersResponse(BaseModel):
    available_providers: List[str]
    default_provider: Optional[str]
    total_providers: int

class EmbeddingModelInfo(BaseModel):
    current_model: str
    available_models: List[str]
    dimension: int
    cache_dir: str

# 全局组件
embeddings_generator = EnhancedEmbeddingsGenerator()
document_indexer = DocumentIndexer()
hybrid_retriever = HybridRetriever()

@router.on_event("startup")
async def startup_event():
    """启动时初始化组件"""
    try:        
        # 初始化增强版嵌入生成器
        await embeddings_generator.initialize("sentence_transformers")
        
        # 初始化文档索引器
        await document_indexer.initialize()
        
        # 初始化混合检索器
        await hybrid_retriever.initialize()
        
        # LLM管理器信息
        provider_info = llm_manager.get_provider_info()
        logger.info(f"✅ LLM提供者: {provider_info['available_providers']}")
        logger.info(f"✅ 默认提供者: {provider_info.get('default_provider', 'None')}")
        
        # 嵌入模型信息
        model_info = embeddings_generator.get_model_info()
        logger.info(f"✅ 嵌入模型: {model_info['current_model']}")
        logger.info(f"✅ 嵌入维度: {model_info['dimension']}")
        
        # 索引器状态
        indexing_stats = await document_indexer.get_indexing_stats()
        logger.info(f"✅ 索引状态: {indexing_stats}")
        
        logger.info("✅ 阶段2增强版API组件初始化完成")
        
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

@router.get("/api/v1/embeddings/info", response_model=EmbeddingModelInfo)
async def get_embedding_info():
    """获取嵌入模型信息"""
    try:
        model_info = embeddings_generator.get_model_info()
        # 确保dimension是整数
        if asyncio.iscoroutine(model_info.get('dimension')):
            model_info['dimension'] = await model_info['dimension']
        
        return EmbeddingModelInfo(**model_info)
    except Exception as e:
        logger.error(f"获取嵌入模型信息失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/embeddings", response_model=EmbeddingResponse)
async def generate_embeddings(request: EmbeddingRequest):
    """生成文本嵌入向量"""
    try:
        if not request.texts:
            raise HTTPException(status_code=400, detail="文本列表不能为空")
        
        if len(request.texts) > 100:
            raise HTTPException(status_code=400, detail="单次最多处理100个文本")
        
        # 生成嵌入向量
        embeddings = await embeddings_generator.generate_embeddings(request.texts)
        
        # 获取维度
        dimension = await embeddings_generator.get_embedding_dimension()
        
        return EmbeddingResponse(
            embeddings=embeddings,
            dimension=dimension,
            provider=embeddings_generator.current_model,
            total_texts=len(request.texts)
        )
        
    except Exception as e:
        logger.error(f"生成嵌入向量失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.post("/api/v1/chat", response_model=ChatResponse)
async def chat_completion(request: ChatRequest):
    """LLM聊天对话 - 集成RAG"""
    try:
        # 1. 提取最新的用户问题
        user_question = ""
        if request.messages and request.messages[-1].role == 'user':
            user_question = request.messages[-1].content
        
        if not user_question:
            # 如果没有用户问题，直接调用通用聊天
            return await llm_manager.chat_completion(
                messages=[{"role": msg.role, "content": msg.content} for msg in request.messages],
                provider=request.provider,
                temperature=request.temperature,
                max_tokens=request.max_tokens
            )

        # 2. RAG流程：执行混合搜索
        sources = []
        try:
            search_request = SearchRequest(query=user_question, top_k=3, search_type="hybrid")
            search_results = await hybrid_retriever.search(search_request)
            for result in search_results:
                sources.append({
                    "id": result.doc_id, "title": result.title, "content": result.content,
                    "score": result.score, "source_type": result.relevance_type
                })
        except Exception as search_error:
            logger.error(f"聊天中的RAG搜索失败: {search_error}")
            sources = []

        # 3. 构建提示
        system_prompt = ""
        if sources:
            knowledge_context = "\n".join([
                f"【文档: {source['title']}】\n{source['content']}\n"
                for source in sources
            ])
            system_prompt = f"""你是用户的智能知识助手，请基于以下知识库信息和对话历史来回答问题。
            
            知识库信息:
            {knowledge_context}
            
            你的任务是：
            1. 优先使用知识库信息回答。
            2. 结合对话历史，保持上下文连贯。
            3. 如果知识库没有相关内容，再利用你的通用知识回答。
            """
        
        # 4. 构建发送给LLM的消息
        messages_to_llm = []
        if system_prompt:
            messages_to_llm.append({"role": "system", "content": system_prompt})
        
        # 移除system角色的旧消息，只保留最新的system_prompt
        for msg in request.messages:
            if msg.role != 'system':
                messages_to_llm.append({"role": msg.role, "content": msg.content})

        # 5. 调用LLM
        response_text = await llm_manager.chat_completion(
            messages=messages_to_llm,
            provider=request.provider,
            temperature=request.temperature,
            max_tokens=request.max_tokens
        )
        
        provider_name = request.provider or llm_manager.default_provider
        
        return ChatResponse(
            message=response_text,
            provider=provider_name,
            usage={"tokens": len(response_text.split())}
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
            reasoning_steps.append("2. 生成问题嵌入向量")
            try:
                # 生成问题的嵌入向量
                question_embeddings = await embeddings_generator.generate_embeddings([request.question])
                question_embedding = question_embeddings[0]
                
                reasoning_steps.append(f"3. 生成嵌入向量成功，维度: {len(question_embedding)}")
                
                # 执行混合搜索
                reasoning_steps.append("4. 执行混合搜索（向量+BM25+图谱）")
                try:
                    search_request = SearchRequest(
                        query=request.question,
                        top_k=request.max_results,
                        search_type="hybrid"
                    )
                    search_results = await hybrid_retriever.search(search_request)
                    
                    # 转换搜索结果为sources格式
                    sources = []
                    for result in search_results:
                        sources.append({
                            "id": result.doc_id,
                            "title": result.title,
                            "content": result.content[:300] + "..." if len(result.content) > 300 else result.content,
                            "score": result.score,
                            "source_type": result.relevance_type,
                            "metadata": result.metadata
                        })
                    
                    reasoning_steps.append(f"5. 检索到 {len(sources)} 个相关文档")
                    
                except Exception as search_error:
                    reasoning_steps.append(f"4. 搜索失败: {str(search_error)}")
                    sources = []
                
            except Exception as e:
                reasoning_steps.append(f"3. 嵌入向量生成失败: {str(e)}")
        
        reasoning_steps.append("6. 构建LLM提示")
        
        # 构建系统提示
        if sources and request.use_rag:
            # 有检索到相关文档，使用RAG模式
            knowledge_context = "\n".join([
                f"【文档{i+1}: {source['title']}】\n{source['content']}\n"
                for i, source in enumerate(sources[:3])  # 只使用前3个最相关的文档
            ])
            
            system_prompt = f"""你是一个智能知识助手，专门帮助用户管理和查询个人知识库。

以下是从知识库中检索到的相关信息：

{knowledge_context}

你的任务是：
1. 仔细阅读上述知识库内容
2. 基于这些内容回答用户的问题
3. 如果知识库内容足够回答问题，优先使用知识库信息
4. 如果知识库信息不足，可以结合你的通用知识补充
5. 明确说明答案的来源（来自知识库还是通用知识）
6. 用简洁、清晰的语言回答

请用中文回答。"""
        else:
            # 没有相关文档或未使用RAG，使用通用模式
            system_prompt = """你是一个智能知识助手，专门帮助用户管理和查询个人知识库。

你的任务是：
1. 理解用户的问题
2. 基于提供的知识库内容给出准确、有用的回答
3. 如果知识库中没有相关信息，诚实地说明并提供一般性的回答
4. 用简洁、清晰的语言回答

请用中文回答。"""

        # 构建对话消息
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": request.question}
        ]
        
        reasoning_steps.append("7. 调用LLM生成回答")
        
        # 调用LLM
        answer = await llm_manager.chat_completion(
            messages=messages,
            provider=request.provider,
            temperature=0.7,
            max_tokens=1000
        )
        
        reasoning_steps.append("8. 整理和返回结果")
        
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

@router.get("/api/v1/test/embeddings")
async def test_embeddings():
    """测试嵌入向量生成"""
    try:
        test_texts = [
            "人工智能是什么？",
            "机器学习的应用领域",
            "深度学习神经网络",
            "自然语言处理技术"
        ]
        
        # 生成嵌入向量
        embeddings = await embeddings_generator.generate_embeddings(test_texts)
        
        # 计算相似度矩阵
        similarities = []
        for i, emb1 in enumerate(embeddings):
            row = []
            for j, emb2 in enumerate(embeddings):
                sim = await embeddings_generator.get_similarity(emb1, emb2)
                row.append(round(sim, 4))
            similarities.append(row)
        
        # 获取模型信息
        model_info = embeddings_generator.get_model_info()
        
        return {
            "test_texts": test_texts,
            "embeddings_shape": f"{len(embeddings)} x {len(embeddings[0]) if embeddings else 0}",
            "similarities": similarities,
            "model_info": model_info,
            "status": "✅ 嵌入向量生成成功"
        }
        
    except Exception as e:
        logger.error(f"嵌入向量测试失败: {e}")
        return {
            "status": "❌ 嵌入向量测试失败",
            "error": str(e),
            "model_info": embeddings_generator.get_model_info()
        }

@router.get("/api/v1/stats")
async def get_stats():
    """获取系统统计信息"""
    try:
        # LLM提供者信息
        llm_info = llm_manager.get_provider_info()
        
        # 嵌入模型信息
        embedding_info = embeddings_generator.get_model_info()
        
        return {
            "llm_providers": llm_info,
            "embedding_model": embedding_info,
            "total_documents": 0,  # 待实现
            "total_embeddings": 0,  # 待实现
            "status": "enhanced_version_v2",
            "features": [
                "在线LLM API支持",
                "千问API集成",
                "DeepSeek API集成", 
                "Sentence Transformers嵌入",
                "多Provider管理",
                "智能聊天对话",
                "RAG查询框架",
                "嵌入向量缓存"
            ]
        }
        
    except Exception as e:
        logger.error(f"获取统计信息失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))