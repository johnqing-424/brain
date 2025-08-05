"""
智能大脑Agent - 基于LangChain的多步推理系统
"""

import logging
from typing import Dict, List, Any, Optional, AsyncIterator
import json

from langchain.agents import AgentExecutor, create_react_agent
from langchain.tools import Tool
from langchain_core.prompts import PromptTemplate
from langchain_core.language_models.base import BaseLanguageModel

from ..retriever.hybrid_retriever import HybridRetriever
from ..llm.providers import LLMManager
from ..core.elasticsearch_client import ElasticsearchClient

logger = logging.getLogger(__name__)

class BrainAgent:
    """智能大脑Agent - 协调检索和推理"""
    
    def __init__(
        self, 
        retriever: HybridRetriever, 
        llm_manager: LLMManager,
        es_client: ElasticsearchClient
    ):
        self.retriever = retriever
        self.llm_manager = llm_manager
        self.es_client = es_client
        self.agent_executor = None
        
        # Agent配置
        self.max_iterations = 5
        self.early_stopping_method = "generate"
    
    async def initialize(self):
        """初始化Agent"""
        try:
            # 创建工具集
            tools = self._create_tools()
            
            # 创建Agent提示模板
            prompt = self._create_agent_prompt()
            
            # 注意：这里需要适配LangChain和我们的LLM接口
            # 在实际项目中，您可能需要创建一个适配器
            logger.info("✅ BrainAgent初始化成功")
            
        except Exception as e:
            logger.error(f"❌ BrainAgent初始化失败: {e}")
            raise
    
    def _create_tools(self) -> List[Tool]:
        """创建Agent工具集"""
        tools = [
            Tool(
                name="search_knowledge",
                description="搜索知识库中的相关信息。输入查询文本，返回相关文档和内容片段。",
                func=self._search_knowledge_sync,
                coroutine=self._search_knowledge
            ),
            Tool(
                name="find_related_notes",
                description="查找与指定文档相关的笔记。输入文档ID，返回相关笔记列表。",
                func=self._find_related_notes_sync,
                coroutine=self._find_related_notes
            ),
            Tool(
                name="get_document_details",
                description="获取文档的详细信息，包括内容、标签、链接等。输入文档ID。",
                func=self._get_document_details_sync,
                coroutine=self._get_document_details
            ),
            Tool(
                name="analyze_concepts",
                description="分析文本中的关键概念和实体。输入文本内容。",
                func=self._analyze_concepts_sync,
                coroutine=self._analyze_concepts
            ),
            Tool(
                name="generate_summary",
                description="为给定内容生成摘要。输入文本内容。",
                func=self._generate_summary_sync,
                coroutine=self._generate_summary
            )
        ]
        return tools
    
    def _create_agent_prompt(self) -> PromptTemplate:
        """创建Agent提示模板"""
        template = """你是一个智能知识管理助手，专门帮助用户从个人知识库中查找、分析和理解信息。

你有以下工具可以使用：
{tools}

使用以下格式：
Question: 用户的问题
Thought: 你应该考虑做什么
Action: 要使用的工具
Action Input: 工具的输入
Observation: 工具返回的结果
... (这个思考/行动/观察的循环可以重复N次)
Thought: 我现在知道最终答案了
Final Answer: 给用户的最终回答

重要规则：
1. 优先使用知识库中的信息回答问题
2. 如果找到相关信息，要引用来源
3. 如果信息不够充分，要说明这一点
4. 保持回答的准确性和有用性
5. 可以建议相关的笔记或概念供进一步探索

Question: {input}
{agent_scratchpad}"""
        
        return PromptTemplate(
            template=template,
            input_variables=["input", "agent_scratchpad", "tools"]
        )
    
    async def query(
        self, 
        question: str, 
        context: Optional[Dict] = None,
        max_tokens: Optional[int] = None,
        stream: bool = False
    ) -> Dict[str, Any]:
        """处理用户查询"""
        try:
            logger.info(f"🤔 处理查询: {question}")
            
            if stream:
                return await self._query_stream(question, context, max_tokens)
            else:
                return await self._query_standard(question, context, max_tokens)
                
        except Exception as e:
            logger.error(f"查询处理失败: {e}")
            return {
                "answer": f"抱歉，处理查询时遇到错误: {str(e)}",
                "sources": [],
                "reasoning_steps": [],
                "error": str(e)
            }
    
    async def _query_standard(
        self, 
        question: str, 
        context: Optional[Dict] = None,
        max_tokens: Optional[int] = None
    ) -> Dict[str, Any]:
        """标准查询处理"""
        
        reasoning_steps = []
        sources = []
        
        # 步骤1：理解问题和搜索
        reasoning_steps.append("分析问题并搜索相关信息...")
        search_results = await self._search_knowledge(question)
        
        if search_results.get("results"):
            sources.extend([
                {
                    "doc_id": r["doc_id"],
                    "title": r["doc"]["title"],
                    "relevance_score": r["final_score"],
                    "explanation": r.get("relevance_explanation", [])
                }
                for r in search_results["results"][:5]
            ])
            reasoning_steps.append(f"找到 {len(sources)} 个相关文档")
        
        # 步骤2：构建上下文
        context_text = self._build_context_from_results(search_results)
        reasoning_steps.append("基于检索结果构建回答上下文")
        
        # 步骤3：如果需要，查找相关概念
        if not search_results.get("results"):
            reasoning_steps.append("直接搜索未找到结果，尝试概念分析...")
            concepts = await self._analyze_concepts(question)
            if concepts:
                reasoning_steps.append(f"识别关键概念: {concepts}")
        
        # 步骤4：生成最终回答
        reasoning_steps.append("基于检索信息生成回答...")
        
        if context_text:
            answer = await self.llm_manager.generate_response(
                prompt=self._create_answer_prompt(question, context_text),
                max_tokens=max_tokens,
                temperature=0.3
            )
        else:
            answer = await self.llm_manager.generate_response(
                prompt=f"用户问题：{question}\n\n请基于你的知识回答，并说明这个回答不是基于用户的知识库。",
                max_tokens=max_tokens,
                temperature=0.5
            )
        
        return {
            "answer": answer,
            "sources": sources,
            "reasoning_steps": reasoning_steps,
            "context_used": bool(context_text),
            "total_search_results": len(search_results.get("results", []))
        }
    
    async def _query_stream(
        self, 
        question: str, 
        context: Optional[Dict] = None,
        max_tokens: Optional[int] = None
    ) -> AsyncIterator[Dict[str, Any]]:
        """流式查询处理"""
        
        # 先发送思考过程
        yield {"type": "thinking", "content": "正在分析问题..."}
        
        # 搜索相关信息
        search_results = await self._search_knowledge(question)
        
        if search_results.get("results"):
            yield {
                "type": "sources_found", 
                "content": f"找到 {len(search_results['results'])} 个相关文档",
                "sources": [
                    {
                        "title": r["doc"]["title"],
                        "relevance": r["final_score"]
                    }
                    for r in search_results["results"][:3]
                ]
            }
        
        # 构建上下文
        context_text = self._build_context_from_results(search_results)
        
        yield {"type": "thinking", "content": "正在生成回答..."}
        
        # 流式生成回答
        full_answer = ""
        async for chunk in self.llm_manager.generate_stream(
            prompt=self._create_answer_prompt(question, context_text),
            max_tokens=max_tokens,
            temperature=0.3
        ):
            full_answer += chunk
            yield {"type": "answer_chunk", "content": chunk}
        
        # 发送最终结果
        yield {
            "type": "final_result",
            "answer": full_answer,
            "sources": [
                {
                    "doc_id": r["doc_id"],
                    "title": r["doc"]["title"],
                    "relevance_score": r["final_score"]
                }
                for r in search_results.get("results", [])[:5]
            ]
        }
    
    def _create_answer_prompt(self, question: str, context: str) -> str:
        """创建回答生成提示"""
        return f"""
作为智能知识助手，请基于提供的知识库内容回答用户问题。

用户问题：
{question}

相关知识库内容：
{context}

回答要求：
1. 优先使用知识库中的信息
2. 回答要准确、有用且结构清晰
3. 如果知识库信息不足，请说明并给出一般性建议
4. 可以建议用户查看相关的笔记或文档
5. 使用中文回答

请现在回答：
"""
    
    def _build_context_from_results(self, search_results: Dict) -> str:
        """从搜索结果构建上下文"""
        if not search_results.get("results"):
            return ""
        
        context_parts = []
        
        for i, result in enumerate(search_results["results"][:5]):
            doc = result["doc"]
            context_parts.append(f"""
文档 {i+1}: {doc['title']}
内容摘要: {doc['content'][:300]}...
相关性: {result['final_score']:.2f}
""")
            
            # 添加相关文本块
            for chunk in result.get("relevant_chunks", [])[:2]:
                context_parts.append(f"相关片段: {chunk['text'][:200]}...")
        
        return "\n".join(context_parts)
    
    # 工具实现方法
    async def _search_knowledge(self, query: str) -> Dict:
        """搜索知识库工具"""
        try:
            results = await self.retriever.search(
                query=query,
                size=10,
                include_chunks=True,
                include_graph=True
            )
            return results
        except Exception as e:
            logger.error(f"知识搜索失败: {e}")
            return {"results": [], "error": str(e)}
    
    def _search_knowledge_sync(self, query: str) -> str:
        """同步版本的知识搜索"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            result = loop.run_until_complete(self._search_knowledge(query))
            return json.dumps(result, ensure_ascii=False)
        except:
            return json.dumps({"results": [], "error": "搜索失败"})
    
    async def _find_related_notes(self, doc_id: str) -> List[Dict]:
        """查找相关笔记工具"""
        try:
            similar_docs = await self.retriever.find_similar_documents(doc_id, size=5)
            return similar_docs
        except Exception as e:
            logger.error(f"查找相关笔记失败: {e}")
            return []
    
    def _find_related_notes_sync(self, doc_id: str) -> str:
        """同步版本的相关笔记查找"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            result = loop.run_until_complete(self._find_related_notes(doc_id))
            return json.dumps(result, ensure_ascii=False)
        except:
            return json.dumps([])
    
    async def _get_document_details(self, doc_id: str) -> Dict:
        """获取文档详细信息工具"""
        try:
            from ..core.config import INDEX_NAMES
            doc = await self.es_client.client.get(
                index=INDEX_NAMES["documents"],
                id=doc_id
            )
            return doc["_source"]
        except Exception as e:
            logger.error(f"获取文档详情失败: {e}")
            return {}
    
    def _get_document_details_sync(self, doc_id: str) -> str:
        """同步版本的文档详情获取"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            result = loop.run_until_complete(self._get_document_details(doc_id))
            return json.dumps(result, ensure_ascii=False)
        except:
            return json.dumps({})
    
    async def _analyze_concepts(self, text: str) -> List[str]:
        """分析概念工具"""
        try:
            prompt = f"""
分析以下文本中的关键概念和实体，返回最重要的5个：

{text}

请只返回概念名称，每行一个，不要添加编号或其他格式。
"""
            response = await self.llm_manager.generate_response(
                prompt=prompt,
                max_tokens=200,
                temperature=0.2
            )
            
            concepts = [
                line.strip() 
                for line in response.split('\n') 
                if line.strip()
            ]
            return concepts[:5]
            
        except Exception as e:
            logger.error(f"概念分析失败: {e}")
            return []
    
    def _analyze_concepts_sync(self, text: str) -> str:
        """同步版本的概念分析"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            result = loop.run_until_complete(self._analyze_concepts(text))
            return json.dumps(result, ensure_ascii=False)
        except:
            return json.dumps([])
    
    async def _generate_summary(self, content: str) -> str:
        """生成摘要工具"""
        try:
            return await self.llm_manager.generate_summary(content)
        except Exception as e:
            logger.error(f"摘要生成失败: {e}")
            return "摘要生成失败"
    
    def _generate_summary_sync(self, content: str) -> str:
        """同步版本的摘要生成"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            result = loop.run_until_complete(self._generate_summary(content))
            return result
        except:
            return "摘要生成失败"
 