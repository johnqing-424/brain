"""
LLM提供者 - 统一接口支持多种大语言模型
"""

import asyncio
import logging
from typing import List, Dict, Any, Optional, AsyncIterator
from abc import ABC, abstractmethod

import httpx
import ollama
from openai import AsyncOpenAI
from anthropic import AsyncAnthropic

from ..core.config import settings

logger = logging.getLogger(__name__)

class LLMProvider(ABC):
    """LLM提供者抽象基类"""
    
    @abstractmethod
    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        stream: bool = False
    ) -> str:
        """生成文本回复"""
        pass
    
    @abstractmethod
    async def generate_stream(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: float = 0.7
    ) -> AsyncIterator[str]:
        """流式生成文本"""
        pass

class OllamaProvider(LLMProvider):
    """Ollama本地LLM提供者"""
    
    def __init__(self, model_name: str = None, base_url: str = None):
        self.model_name = model_name or settings.OLLAMA_MODEL
        self.base_url = base_url or settings.OLLAMA_URL
        self.client = ollama.AsyncClient(host=self.base_url)
    
    async def initialize(self):
        """初始化并测试连接"""
        try:
            # 测试连接
            models = await self.client.list()
            available_models = [m["name"] for m in models.get("models", [])]
            
            if self.model_name not in available_models:
                logger.warning(f"模型 {self.model_name} 未找到，可用模型: {available_models}")
                if available_models:
                    self.model_name = available_models[0]
                    logger.info(f"使用替代模型: {self.model_name}")
            
            logger.info(f"✅ Ollama连接成功: {self.model_name}")
            
        except Exception as e:
            logger.error(f"❌ Ollama连接失败: {e}")
            raise
    
    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        stream: bool = False
    ) -> str:
        """生成文本回复"""
        try:
            # 转换消息格式
            ollama_messages = self._convert_messages(messages)
            
            response = await self.client.chat(
                model=self.model_name,
                messages=ollama_messages,
                stream=False,
                options={
                    "temperature": temperature,
                    "num_predict": max_tokens or 2048
                }
            )
            
            return response["message"]["content"]
            
        except Exception as e:
            logger.error(f"Ollama生成失败: {e}")
            raise
    
    async def generate_stream(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: float = 0.7
    ) -> AsyncIterator[str]:
        """流式生成文本"""
        try:
            ollama_messages = self._convert_messages(messages)
            
            stream = await self.client.chat(
                model=self.model_name,
                messages=ollama_messages,
                stream=True,
                options={
                    "temperature": temperature,
                    "num_predict": max_tokens or 2048
                }
            )
            
            async for chunk in stream:
                if chunk.get("message", {}).get("content"):
                    yield chunk["message"]["content"]
                    
        except Exception as e:
            logger.error(f"Ollama流式生成失败: {e}")
            raise
    
    def _convert_messages(self, messages: List[Dict[str, str]]) -> List[Dict[str, str]]:
        """转换消息格式"""
        return [
            {
                "role": msg["role"],
                "content": msg["content"]
            }
            for msg in messages
        ]

class OpenAIProvider(LLMProvider):
    """OpenAI LLM提供者"""
    
    def __init__(self, api_key: str = None, model_name: str = None):
        self.api_key = api_key or settings.OPENAI_API_KEY
        self.model_name = model_name or settings.OPENAI_MODEL
        
        if not self.api_key:
            raise ValueError("OpenAI API密钥未配置")
        
        self.client = AsyncOpenAI(api_key=self.api_key)
    
    async def initialize(self):
        """初始化"""
        logger.info(f"✅ OpenAI客户端初始化: {self.model_name}")
    
    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        stream: bool = False
    ) -> str:
        """生成文本回复"""
        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=False
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"OpenAI生成失败: {e}")
            raise
    
    async def generate_stream(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: float = 0.7
    ) -> AsyncIterator[str]:
        """流式生成文本"""
        try:
            stream = await self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                max_tokens=max_tokens,
                temperature=temperature,
                stream=True
            )
            
            async for chunk in stream:
                if chunk.choices[0].delta.content:
                    yield chunk.choices[0].delta.content
                    
        except Exception as e:
            logger.error(f"OpenAI流式生成失败: {e}")
            raise

class AnthropicProvider(LLMProvider):
    """Anthropic Claude提供者"""
    
    def __init__(self, api_key: str = None, model_name: str = None):
        self.api_key = api_key or settings.ANTHROPIC_API_KEY
        self.model_name = model_name or settings.ANTHROPIC_MODEL
        
        if not self.api_key:
            raise ValueError("Anthropic API密钥未配置")
        
        self.client = AsyncAnthropic(api_key=self.api_key)
    
    async def initialize(self):
        """初始化"""
        logger.info(f"✅ Anthropic客户端初始化: {self.model_name}")
    
    async def generate(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        stream: bool = False
    ) -> str:
        """生成文本回复"""
        try:
            # Claude需要分离system message
            system_msg = ""
            user_messages = []
            
            for msg in messages:
                if msg["role"] == "system":
                    system_msg = msg["content"]
                else:
                    user_messages.append(msg)
            
            response = await self.client.messages.create(
                model=self.model_name,
                max_tokens=max_tokens or 2048,
                temperature=temperature,
                system=system_msg,
                messages=user_messages
            )
            
            return response.content[0].text
            
        except Exception as e:
            logger.error(f"Anthropic生成失败: {e}")
            raise
    
    async def generate_stream(
        self,
        messages: List[Dict[str, str]],
        max_tokens: Optional[int] = None,
        temperature: float = 0.7
    ) -> AsyncIterator[str]:
        """流式生成文本"""
        try:
            system_msg = ""
            user_messages = []
            
            for msg in messages:
                if msg["role"] == "system":
                    system_msg = msg["content"]
                else:
                    user_messages.append(msg)
            
            stream = await self.client.messages.create(
                model=self.model_name,
                max_tokens=max_tokens or 2048,
                temperature=temperature,
                system=system_msg,
                messages=user_messages,
                stream=True
            )
            
            async for chunk in stream:
                if hasattr(chunk, 'delta') and hasattr(chunk.delta, 'text'):
                    yield chunk.delta.text
                    
        except Exception as e:
            logger.error(f"Anthropic流式生成失败: {e}")
            raise

class LLMManager:
    """LLM管理器 - 统一接口"""
    
    def __init__(self, provider: str = None):
        self.provider_name = provider or settings.DEFAULT_LLM_PROVIDER
        self.provider: Optional[LLMProvider] = None
    
    async def initialize(self):
        """初始化LLM提供者"""
        try:
            if self.provider_name == "ollama":
                self.provider = OllamaProvider()
            elif self.provider_name == "openai":
                self.provider = OpenAIProvider()
            elif self.provider_name == "anthropic":
                self.provider = AnthropicProvider()
            else:
                # 默认使用Ollama
                self.provider = OllamaProvider()
                logger.warning(f"未知LLM提供者 {self.provider_name}，使用默认Ollama")
            
            await self.provider.initialize()
            logger.info(f"✅ LLM管理器初始化成功: {self.provider_name}")
            
        except Exception as e:
            logger.error(f"❌ LLM管理器初始化失败: {e}")
            raise
    
    async def generate_response(
        self,
        prompt: str,
        context: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7,
        stream: bool = False
    ) -> str:
        """生成回复"""
        if not self.provider:
            await self.initialize()
        
        # 构建消息
        messages = []
        
        if context:
            messages.append({
                "role": "system",
                "content": f"基于以下知识库内容回答问题：\n\n{context}"
            })
        
        messages.append({
            "role": "user",
            "content": prompt
        })
        
        return await self.provider.generate(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature,
            stream=stream
        )
    
    async def generate_stream(
        self,
        prompt: str,
        context: Optional[str] = None,
        max_tokens: Optional[int] = None,
        temperature: float = 0.7
    ) -> AsyncIterator[str]:
        """流式生成回复"""
        if not self.provider:
            await self.initialize()
        
        messages = []
        
        if context:
            messages.append({
                "role": "system",
                "content": f"基于以下知识库内容回答问题：\n\n{context}"
            })
        
        messages.append({
            "role": "user",
            "content": prompt
        })
        
        async for chunk in self.provider.generate_stream(
            messages=messages,
            max_tokens=max_tokens,
            temperature=temperature
        ):
            yield chunk
    
    async def generate_summary(self, content: str, max_length: int = 200) -> str:
        """生成内容摘要"""
        prompt = f"""
请为以下内容生成一个简洁的摘要，长度控制在{max_length}字以内：

{content[:2000]}  # 限制输入长度

要求：
1. 保留关键信息和主要观点
2. 使用清晰简洁的语言
3. 突出重点内容
"""
        
        return await self.generate_response(
            prompt=prompt,
            max_tokens=max_length + 50,
            temperature=0.3
        )
    
    async def suggest_links(self, content: str, existing_notes: List[str]) -> List[str]:
        """推荐相关链接"""
        notes_context = "\n".join(existing_notes[:10])  # 限制数量
        
        prompt = f"""
基于以下内容，从现有笔记中推荐最相关的3-5个链接：

当前内容：
{content[:1000]}

现有笔记：
{notes_context}

请返回最相关的笔记标题，每行一个，不要添加额外说明。
"""
        
        response = await self.generate_response(
            prompt=prompt,
            max_tokens=200,
            temperature=0.2
        )
        
        # 解析推荐结果
        suggestions = [
            line.strip() 
            for line in response.split('\n') 
            if line.strip() and not line.startswith('#')
        ]
        
        return suggestions[:5]
 