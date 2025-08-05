"""
智能问答API路由
"""

import logging
from typing import Dict, List, Optional, Any
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..qa.intelligent_qa import IntelligentQA, QARequest, QAResponse
from ..llm.providers_enhanced import llm_manager

logger = logging.getLogger(__name__)
router = APIRouter()

# 请求/响应模型
class QuestionRequest(BaseModel):
    question: str
    max_context_length: int = 2000
    search_top_k: int = 5
    search_type: str = "hybrid"
    include_sources: bool = True
    conversation_history: Optional[List[Dict]] = None

class AnswerResponse(BaseModel):
    question: str
    answer: str
    sources: List[Dict]
    confidence: float
    search_results_count: int
    generation_time: float
    search_time: float
    related_questions: Optional[List[str]] = None

class QuickQuestionRequest(BaseModel):
    question: str

# 全局问答系统实例
qa_system = IntelligentQA(llm_manager_instance=llm_manager)

@router.on_event("startup")
async def init_qa():
    """初始化问答系统"""
    try:
        await qa_system.initialize()
        logger.info("✅ 问答系统初始化完成")
    except Exception as e:
        logger.error(f"问答系统初始化失败: {e}")

@router.post("/api/v1/qa/ask", response_model=AnswerResponse)
async def ask_question(question_request: QuestionRequest):
    """智能问答接口"""
    try:
        # 创建问答请求
        qa_request = QARequest(
            question=question_request.question,
            max_context_length=question_request.max_context_length,
            search_top_k=question_request.search_top_k,
            search_type=question_request.search_type,
            include_sources=question_request.include_sources,
            conversation_history=question_request.conversation_history
        )
        
        # 处理问答
        qa_response = await qa_system.ask(qa_request)
        
        # 生成相关问题建议
        related_questions = []
        if qa_response.sources:
            context = "\n".join([source["excerpt"] for source in qa_response.sources[:2]])
            related_questions = await qa_system.get_related_questions(
                question_request.question, 
                context
            )
        
        return AnswerResponse(
            question=qa_response.question,
            answer=qa_response.answer,
            sources=qa_response.sources,
            confidence=qa_response.confidence,
            search_results_count=qa_response.search_results_count,
            generation_time=qa_response.generation_time,
            search_time=qa_response.search_time,
            related_questions=related_questions
        )
        
    except Exception as e:
        logger.error(f"问答处理失败: {e}")
        raise HTTPException(status_code=500, detail=f"问答处理失败: {str(e)}")

@router.post("/api/v1/qa/quick")
async def quick_ask(question_request: QuickQuestionRequest):
    """快速问答接口 - 通用知识"""
    try:
        # 直接调用LLM，不使用RAG
        messages = [
            {"role": "system", "content": "你是一个通用知识问答助手，请简洁、准确地回答用户的问题。"},
            {"role": "user", "content": question_request.question}
        ]
        
        answer = await llm_manager.chat_completion(
            messages=messages,
            temperature=0.7,
            max_tokens=1000
        )
        
        return {
            "question": question_request.question,
            "answer": answer,
            "sources": [],
            "search_results_count": 0
        }
        
    except Exception as e:
        logger.error(f"快速问答处理失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/qa/test")
async def test_qa():
    """测试问答功能"""
    try:
        test_questions = [
            "什么是机器学习？",
            "深度学习有哪些应用？",
            "人工智能的主要类型是什么？"
        ]
        
        results = []
        for question in test_questions:
            qa_request = QARequest(
                question=question,
                search_top_k=3,
                include_sources=False
            )
            
            qa_response = await qa_system.ask(qa_request)
            
            results.append({
                "question": question,
                "answer_preview": qa_response.answer[:100] + "..." if len(qa_response.answer) > 100 else qa_response.answer,
                "confidence": qa_response.confidence,
                "source_count": qa_response.search_results_count,
                "response_time": qa_response.generation_time + qa_response.search_time
            })
        
        return {
            "status": "success",
            "message": "问答功能测试完成",
            "test_results": results
        }
        
    except Exception as e:
        logger.error(f"问答测试失败: {e}")
        return {
            "status": "failed",
            "message": f"问答测试失败: {str(e)}",
            "test_results": []
        }

@router.get("/api/v1/qa/capabilities")
async def get_qa_capabilities():
    """获取问答系统能力"""
    return {
        "features": [
            "基于Graph-RAG的智能检索",
            "多模态搜索融合（向量+关键词+图谱）", 
            "上下文感知的回答生成",
            "置信度评估",
            "源文档引用",
            "相关问题推荐",
            "对话历史支持"
        ],
        "search_types": ["hybrid", "vector", "bm25", "graph"],
        "supported_languages": ["中文", "English"],
        "max_context_length": 2000,
        "max_search_results": 10,
        "confidence_threshold": 0.3
    }

@router.post("/api/v1/qa/summarize")
async def summarize_topic(question_request: QuestionRequest):
    """主题总结接口"""
    try:
        from ..retriever.hybrid_retriever import SearchRequest
        
        # 搜索相关内容
        search_request = SearchRequest(
            query=question_request.question,
            top_k=question_request.search_top_k,
            search_type=question_request.search_type
        )
        
        search_results = await qa_system.retriever.search(search_request)
        
        if not search_results:
            return {
                "topic": question_request.question,
                "summary": "没有找到相关内容进行总结。",
                "source_count": 0
            }
        
        # 生成总结
        summary = await qa_system.summarize_search_results(search_results)
        
        return {
            "topic": question_request.question,
            "summary": summary,
            "source_count": len(search_results),
            "sources": [
                {
                    "title": result.title,
                    "path": result.path,
                    "score": result.score
                }
                for result in search_results[:5]
            ]
        }
        
    except Exception as e:
        logger.error(f"主题总结失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/api/v1/qa/stats")
async def get_qa_stats():
    """获取问答系统统计"""
    try:
        return {
            "system": "智能问答系统",
            "version": "3.0.0-stage3",
            "components": {
                "retriever": "Graph-RAG混合检索",
                "generator": "多提供者LLM",
                "fusion": "多信号融合排序"
            },
            "capabilities": {
                "question_answering": "基于检索的生成式问答",
                "summarization": "文档和主题总结",
                "recommendations": "相关问题推荐",
                "confidence_scoring": "回答置信度评估"
            },
            "performance": {
                "avg_search_time": "< 2s",
                "avg_generation_time": "< 3s",
                "supported_context_length": "2000 chars",
                "max_sources": 10
            }
        }
    except Exception as e:
        logger.error(f"获取问答统计失败: {e}")
        raise HTTPException(status_code=500, detail=str(e))