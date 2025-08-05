"""
增强版LLM提供者 - 支持国产大模型API
"""

import asyncio
import logging
from typing import Dict, List, Any, Optional, AsyncGenerator
from abc import ABC, abstractmethod
import json
import httpx

from ..core.config import settings

logger = logging.getLogger(__name__)

class LLMProvider(ABC):
    """LLM提供者抽象基类"""
    
    @abstractmethod
    async def chat_completion(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """聊天对话"""
        pass
    
    @abstractmethod
    async def embedding(self, text: str) -> List[float]:
        """文本嵌入"""
        pass
    
    @property
    @abstractmethod
    def name(self) -> str:
        """提供者名称"""
        pass

class QwenProvider(LLMProvider):
    """阿里千问API提供者"""
    
    def __init__(self, api_key: str, model: str = "qwen-turbo"):
        self.api_key = api_key
        self.model = model
        self._client = None
    
    @property
    def client(self):
        """获取DashScope客户端"""
        if self._client is None:
            try:
                import dashscope
                dashscope.api_key = self.api_key
                self._client = dashscope
            except ImportError:
                logger.error("请安装dashscope: pip install dashscope")
                raise
        return self._client
    
    @property
    def name(self) -> str:
        return "qwen"
    
    async def chat_completion(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """千问聊天对话"""
        try:
            # 转换消息格式
            qwen_messages = []
            for msg in messages:
                qwen_messages.append({
                    'role': msg['role'],
                    'content': msg['content']
                })
            
            response = self.client.Generation.call(
                model=self.model,
                messages=qwen_messages,
                temperature=kwargs.get('temperature', 0.7),
                max_tokens=kwargs.get('max_tokens', 2000),
                result_format='message'
            )
            
            if response.status_code == 200:
                return response.output.choices[0].message.content
            else:
                logger.error(f"千问API调用失败: {response}")
                raise Exception(f"千问API调用失败: {response.message}")
            
        except Exception as e:
            logger.error(f"千问聊天对话失败: {e}")
            raise
    
    async def embedding(self, text: str) -> List[float]:
        """千问文本嵌入"""
        try:
            response = self.client.TextEmbedding.call(
                model='text-embedding-v1',
                input=text
            )
            
            if response.status_code == 200:
                return response.output.embeddings[0].embedding
            else:
                logger.error(f"千问嵌入API调用失败: {response}")
                raise Exception(f"千问嵌入API调用失败: {response.message}")
            
        except Exception as e:
            logger.error(f"千问文本嵌入失败: {e}")
            raise

class DeepSeekProvider(LLMProvider):
    """DeepSeek API提供者"""
    
    def __init__(self, api_key: str, model: str = "deepseek-chat"):
        self.api_key = api_key
        self.model = model
        self.base_url = "https://api.deepseek.com/v1"
    
    @property
    def name(self) -> str:
        return "deepseek"
    
    async def chat_completion(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """DeepSeek聊天对话"""
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": kwargs.get('temperature', 0.7),
                        "max_tokens": kwargs.get('max_tokens', 2000),
                        "stream": False
                    },
                    timeout=30.0
                )
                
                if response.status_code == 200:
                    result = response.json()
                    return result['choices'][0]['message']['content']
                else:
                    logger.error(f"DeepSeek API调用失败: {response.status_code} - {response.text}")
                    raise Exception(f"DeepSeek API调用失败: {response.status_code}")
                
        except Exception as e:
            logger.error(f"DeepSeek聊天对话失败: {e}")
            raise
    
    async def embedding(self, text: str) -> List[float]:
        """DeepSeek暂不支持嵌入，使用fallback"""
        logger.warning("DeepSeek暂不支持嵌入功能，使用默认嵌入")
        # 这里可以fallback到其他嵌入服务
        raise NotImplementedError("DeepSeek暂不支持嵌入功能")

class OpenAIProvider(LLMProvider):
    """OpenAI API提供者"""
    
    def __init__(self, api_key: str, model: str = "gpt-3.5-turbo"):
        self.api_key = api_key
        self.model = model
        self._client = None
    
    @property
    def client(self):
        """获取OpenAI客户端"""
        if self._client is None:
            try:
                import openai
                self._client = openai.OpenAI(api_key=self.api_key)
            except ImportError:
                logger.error("请安装openai: pip install openai")
                raise
        return self._client
    
    @property
    def name(self) -> str:
        return "openai"
    
    async def chat_completion(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """OpenAI聊天对话"""
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=kwargs.get('temperature', 0.7),
                max_tokens=kwargs.get('max_tokens', 2000)
            )
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"OpenAI聊天对话失败: {e}")
            raise
    
    async def embedding(self, text: str) -> List[float]:
        """OpenAI文本嵌入"""
        try:
            response = self.client.embeddings.create(
                model="text-embedding-3-small",
                input=text
            )
            return response.data[0].embedding
            
        except Exception as e:
            logger.error(f"OpenAI文本嵌入失败: {e}")
            raise

class AnthropicProvider(LLMProvider):
    """Anthropic Claude API提供者"""
    
    def __init__(self, api_key: str, model: str = "claude-3-haiku-20240307"):
        self.api_key = api_key
        self.model = model
        self._client = None
    
    @property
    def client(self):
        """获取Anthropic客户端"""
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                logger.error("请安装anthropic: pip install anthropic")
                raise
        return self._client
    
    @property
    def name(self) -> str:
        return "anthropic"
    
    async def chat_completion(self, messages: List[Dict[str, str]], **kwargs) -> str:
        """Anthropic聊天对话"""
        try:
            # Claude需要分离system message
            system_msg = None
            user_messages = []
            
            for msg in messages:
                if msg['role'] == 'system':
                    system_msg = msg['content']
                else:
                    user_messages.append(msg)
            
            response = self.client.messages.create(
                model=self.model,
                max_tokens=kwargs.get('max_tokens', 2000),
                temperature=kwargs.get('temperature', 0.7),
                system=system_msg,
                messages=user_messages
            )
            return response.content[0].text
            
        except Exception as e:
            logger.error(f"Anthropic聊天对话失败: {e}")
            raise
    
    async def embedding(self, text: str) -> List[float]:
        """Anthropic暂不支持嵌入"""
        logger.warning("Anthropic暂不支持嵌入功能")
        raise NotImplementedError("Anthropic暂不支持嵌入功能")

class LLMManager:
    """LLM管理器 - 统一管理多个提供者"""
    
    def __init__(self):
        self.providers: Dict[str, LLMProvider] = {}
        self.default_provider = None
        self._initialize_providers()
    
    def _initialize_providers(self):
        """初始化所有可用的提供者"""
        try:
            # 千问
            if hasattr(settings, 'QWEN_API_KEY') and settings.QWEN_API_KEY:
                self.providers['qwen'] = QwenProvider(
                    api_key=settings.QWEN_API_KEY,
                    model=getattr(settings, 'QWEN_MODEL', 'qwen-turbo')
                )
                logger.info("✅ 千问API提供者已初始化")
            
            # DeepSeek
            if hasattr(settings, 'DEEPSEEK_API_KEY') and settings.DEEPSEEK_API_KEY:
                self.providers['deepseek'] = DeepSeekProvider(
                    api_key=settings.DEEPSEEK_API_KEY,
                    model=getattr(settings, 'DEEPSEEK_MODEL', 'deepseek-chat')
                )
                logger.info("✅ DeepSeek API提供者已初始化")
            
            # OpenAI
            if hasattr(settings, 'OPENAI_API_KEY') and settings.OPENAI_API_KEY:
                self.providers['openai'] = OpenAIProvider(
                    api_key=settings.OPENAI_API_KEY,
                    model=getattr(settings, 'OPENAI_MODEL', 'gpt-3.5-turbo')
                )
                logger.info("✅ OpenAI API提供者已初始化")
            
            # Anthropic
            if hasattr(settings, 'ANTHROPIC_API_KEY') and settings.ANTHROPIC_API_KEY:
                self.providers['anthropic'] = AnthropicProvider(
                    api_key=settings.ANTHROPIC_API_KEY,
                    model=getattr(settings, 'ANTHROPIC_MODEL', 'claude-3-haiku-20240307')
                )
                logger.info("✅ Anthropic API提供者已初始化")
            
            # 设置默认提供者
            if 'qwen' in self.providers:
                self.default_provider = 'qwen'
            elif 'deepseek' in self.providers:
                self.default_provider = 'deepseek'
            elif 'openai' in self.providers:
                self.default_provider = 'openai'
            elif 'anthropic' in self.providers:
                self.default_provider = 'anthropic'
            
            logger.info(f"🎯 默认LLM提供者: {self.default_provider}")
            logger.info(f"📊 可用提供者: {list(self.providers.keys())}")
            
        except Exception as e:
            logger.error(f"初始化LLM提供者失败: {e}")
    
    def get_provider(self, provider_name: Optional[str] = None) -> LLMProvider:
        """获取指定的提供者"""
        name = provider_name or self.default_provider
        
        if not name or name not in self.providers:
            raise ValueError(f"未找到LLM提供者: {name}，可用提供者: {list(self.providers.keys())}")
        
        return self.providers[name]
    
    async def chat_completion(self, messages: List[Dict[str, str]], 
                            provider: Optional[str] = None, **kwargs) -> str:
        """聊天对话"""
        llm_provider = self.get_provider(provider)
        return await llm_provider.chat_completion(messages, **kwargs)
    
    async def embedding(self, text: str, provider: Optional[str] = None) -> List[float]:
        """文本嵌入"""
        llm_provider = self.get_provider(provider)
        return await llm_provider.embedding(text)
    
    def list_providers(self) -> List[str]:
        """列出所有可用提供者"""
        return list(self.providers.keys())
    
    def get_provider_info(self) -> Dict[str, Any]:
        """获取提供者信息"""
        return {
            "available_providers": list(self.providers.keys()),
            "default_provider": self.default_provider,
            "total_providers": len(self.providers)
        }

# 全局LLM管理器实例
llm_manager = LLMManager()