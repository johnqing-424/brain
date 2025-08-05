"""
智能问答系统 - 基于Graph-RAG检索的LLM推理
"""

import logging
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from datetime import datetime

from ..retriever.hybrid_retriever import HybridRetriever, SearchRequest, SearchResult
from ..llm.providers_enhanced import llm_manager, LLMManager

logger = logging.getLogger(__name__)

@dataclass
class QARequest:
    """问答请求"""
    question: str
    max_context_length: int = 2000
    search_top_k: int = 5
    search_type: str = "hybrid"
    include_sources: bool = True
    conversation_history: Optional[List[Dict]] = None

@dataclass
class QAResponse:
    """问答响应"""
    question: str
    answer: str
    sources: List[Dict]
    confidence: float
    search_results_count: int
    generation_time: float
    search_time: float

class IntelligentQA:
    """智能问答系统"""
    
    def __init__(self, llm_manager_instance=None):
        self.retriever = HybridRetriever()
        self.llm_manager = llm_manager_instance or llm_manager
        self._initialized = False
        
    async def initialize(self):
        """初始化问答系统"""
        try:
            # 初始化检索器
            await self.retriever.initialize()
            
            self._initialized = True
            logger.info("✅ 智能问答系统初始化完成")
            return True
            
        except Exception as e:
            logger.error(f"智能问答系统初始化失败: {e}")
            return False
    
    async def ask(self, request: QARequest) -> QAResponse:
        """处理问答请求"""
        if not self._initialized:
            await self.initialize()
        
        try:
            import time
            total_start = time.time()
            
            # 1. 检索相关文档
            search_start = time.time()
            search_request = SearchRequest(
                query=request.question,
                top_k=request.search_top_k,
                search_type=request.search_type,
                include_relations=True
            )
            
            search_results = await self.retriever.search(search_request)
            search_time = time.time() - search_start
            
            if not search_results:
                return QAResponse(
                    question=request.question,
                    answer="抱歉，我没有找到相关的信息来回答您的问题。",
                    sources=[],
                    confidence=0.0,
                    search_results_count=0,
                    generation_time=0.0,
                    search_time=search_time
                )
            
            # 2. 构建上下文
            context = self._build_context(search_results, request.max_context_length)
            
            # 3. 生成回答
            generation_start = time.time()
            answer, confidence = await self._generate_answer(
                request.question, 
                context, 
                request.conversation_history
            )
            generation_time = time.time() - generation_start
            
            # 4. 准备源信息
            sources = self._prepare_sources(search_results) if request.include_sources else []
            
            return QAResponse(
                question=request.question,
                answer=answer,
                sources=sources,
                confidence=confidence,
                search_results_count=len(search_results),
                generation_time=generation_time,
                search_time=search_time
            )
            
        except Exception as e:
            logger.error(f"问答处理失败: {e}")
            return QAResponse(
                question=request.question,
                answer=f"处理您的问题时发生错误: {str(e)}",
                sources=[],
                confidence=0.0,
                search_results_count=0,
                generation_time=0.0,
                search_time=0.0
            )
    
    def _build_context(self, search_results: List[SearchResult], max_length: int) -> str:
        """构建问答上下文"""
        context_parts = []
        current_length = 0
        
        for i, result in enumerate(search_results):
            # 构建单个文档的上下文
            doc_context = f"文档 {i+1}: {result.title}\n"
            doc_context += f"路径: {result.path}\n"
            
            # 添加内容
            content = result.content
            if result.highlight:
                # 如果有高亮，优先使用高亮内容
                content = result.highlight
            
            doc_context += f"内容: {content}\n"
            
            # 添加关系信息
            if result.relations:
                relations = [f"{r['type']}: {r['target']}" for r in result.relations[:3]]
                doc_context += f"相关概念: {', '.join(relations)}\n"
            
            doc_context += f"相关度: {result.score:.3f}\n\n"
            
            # 检查长度限制
            if current_length + len(doc_context) > max_length:
                if context_parts:  # 至少包含一个文档
                    break
                else:
                    # 截断当前文档以适应长度限制
                    available_length = max_length - current_length - 200  # 保留一些缓冲
                    if available_length > 0:
                        truncated_content = content[:available_length] + "..."
                        doc_context = f"文档 {i+1}: {result.title}\n内容: {truncated_content}\n\n"
                        context_parts.append(doc_context)
                    break
            
            context_parts.append(doc_context)
            current_length += len(doc_context)
        
        return "".join(context_parts)
    
    async def _generate_answer(self, question: str, context: str, history: Optional[List[Dict]] = None) -> tuple[str, float]:
        """生成智能回答"""
        try:
            # 构建提示词
            system_prompt = """你是一个智能知识助手，基于提供的文档内容回答用户问题。

回答要求：
1. 基于提供的文档内容回答，不要编造信息
2. 如果文档中没有相关信息，请明确说明
3. 引用具体的文档内容支持你的回答
4. 保持回答简洁、准确、有条理
5. 使用中文回答

文档内容：
{context}
"""
            
            # 构建用户消息
            user_message = f"问题：{question}"
            
            # 添加对话历史
            messages = [{"role": "system", "content": system_prompt.format(context=context)}]
            
            if history:
                # 添加历史对话
                for hist in history[-3:]:  # 最多包含最近3轮对话
                    messages.append({"role": "user", "content": hist.get("question", "")})
                    messages.append({"role": "assistant", "content": hist.get("answer", "")})
            
            messages.append({"role": "user", "content": user_message})
            
            # 生成回答
            response = await self.llm_manager.chat_completion(
                messages=messages,
                temperature=0.1,  # 低温度以获得更准确的回答
                max_tokens=1000
            )
            
            if response and isinstance(response, str) and response.strip():
                answer = response.strip()
                
                # 简单的置信度计算
                confidence = self._calculate_confidence(question, context, answer)
                
                return answer, confidence
            else:
                return "抱歉，生成回答时发生错误。", 0.0
                
        except Exception as e:
            logger.error(f"生成回答失败: {e}")
            return f"生成回答时发生错误: {str(e)}", 0.0
    
    def _calculate_confidence(self, question: str, context: str, answer: str) -> float:
        """计算回答置信度"""
        try:
            confidence = 0.5  # 基础置信度
            
            # 基于上下文长度调整
            if len(context) > 500:
                confidence += 0.2
            elif len(context) > 200:
                confidence += 0.1
            
            # 基于回答长度调整
            if len(answer) > 100:
                confidence += 0.1
            
            # 检查是否包含"不知道"、"没有信息"等表述
            uncertain_phrases = ["不知道", "没有信息", "无法回答", "抱歉", "不确定"]
            if any(phrase in answer for phrase in uncertain_phrases):
                confidence -= 0.3
            
            # 检查是否引用了具体内容
            if "根据" in answer or "文档" in answer or "内容" in answer:
                confidence += 0.1
            
            return max(0.0, min(1.0, confidence))
            
        except Exception:
            return 0.5
    
    def _prepare_sources(self, search_results: List[SearchResult]) -> List[Dict]:
        """准备源信息"""
        sources = []
        
        for i, result in enumerate(search_results):
            source = {
                "id": i + 1,
                "title": result.title,
                "path": result.path,
                "score": round(result.score, 3),
                "type": result.relevance_type,
                "excerpt": result.content[:200] + "..." if len(result.content) > 200 else result.content,
                "metadata": {
                    "chunk_id": result.chunk_id,
                    "word_count": result.metadata.get("word_count", 0) if result.metadata else 0,
                    "tags": result.metadata.get("tags", []) if result.metadata else []
                }
            }
            
            # 添加高亮信息
            if result.highlight:
                source["highlight"] = result.highlight
            
            # 添加关系信息
            if result.relations:
                source["relations"] = result.relations[:3]  # 最多显示3个关系
            
            sources.append(source)
        
        return sources
    
    async def get_related_questions(self, question: str, context: str) -> List[str]:
        """生成相关问题建议"""
        try:
            prompt = f"""基于以下问题和上下文，生成3个相关的后续问题。

原问题：{question}

上下文：{context[:500]}...

请生成3个相关且有价值的问题，每行一个问题："""
            
            response = await self.llm_manager.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.3,
                max_tokens=200
            )
            
            if response and isinstance(response, str) and response.strip():
                questions = response.strip().split("\n")
                # 过滤和清理问题
                related_questions = []
                for q in questions:
                    q = q.strip()
                    if q and q.endswith("?") and len(q) > 10:
                        # 移除编号
                        if q[0].isdigit():
                            q = q[2:].strip()
                        related_questions.append(q)
                
                return related_questions[:3]
            
        except Exception as e:
            logger.error(f"生成相关问题失败: {e}")
        
        return []
    
    async def summarize_search_results(self, search_results: List[SearchResult]) -> str:
        """总结搜索结果"""
        try:
            if not search_results:
                return "没有找到相关内容。"
            
            # 构建摘要上下文
            summary_context = ""
            for i, result in enumerate(search_results[:3]):  # 只总结前3个结果
                summary_context += f"文档{i+1}: {result.title}\n{result.content[:300]}...\n\n"
            
            prompt = f"""请为以下搜索结果写一个简洁的总结：

{summary_context}

要求：
1. 用2-3句话概括主要内容
2. 突出关键概念和要点
3. 使用中文回答"""
            
            response = await self.llm_manager.chat_completion(
                messages=[{"role": "user", "content": prompt}],
                temperature=0.2,
                max_tokens=300
            )
            
            if response and isinstance(response, str) and response.strip():
                return response.strip()
            
        except Exception as e:
            logger.error(f"总结搜索结果失败: {e}")
        
        return "搜索结果总结生成失败。"