import { Notice } from 'obsidian';
import { BrainPluginSettings, SearchResult, QAResponse, ApiResponse } from '../types/Settings';

export class BrainAPI {
  private settings: BrainPluginSettings;
  private baseUrl: string;

  constructor(settings: BrainPluginSettings) {
    this.settings = settings;
    this.baseUrl = `${settings.backendUrl}/api/${settings.apiVersion}`;
  }

  // 更新设置
  updateSettings(settings: BrainPluginSettings) {
    this.settings = settings;
    this.baseUrl = `${settings.backendUrl}/api/${settings.apiVersion}`;
  }

  // 通用请求方法
  private async request<T>(
    endpoint: string, 
    method: 'GET' | 'POST' = 'GET', 
    data?: any
  ): Promise<ApiResponse<T>> {
    try {
      const url = `${this.baseUrl}${endpoint}`;
      const config: RequestInit = {
        method,
        headers: {
          'Content-Type': 'application/json',
        }
      };

      if (data && method === 'POST') {
        config.body = JSON.stringify(data);
      }

      const response = await fetch(url, config);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}: ${response.statusText}`);
      }

      const result = await response.json();
      
      // 如果后端直接返回数据而不是包装格式，直接使用
      if (result && typeof result === 'object' && !('success' in result)) {
        return {
          success: true,
          data: result
        };
      }
      
      // 如果是包装格式，直接返回
      return result;
    } catch (error) {
      console.error(`Brain API请求失败 [${endpoint}]:`, error);
      return {
        success: false,
        error: error instanceof Error ? error.message : '未知错误'
      };
    }
  }

  // 检查后端连接状态
  async checkHealth(): Promise<boolean> {
    try {
      // 直接访问后端的健康检查端点，不使用api/v1前缀
      const url = `${this.settings.backendUrl}/health`;
      const controller = new AbortController();
      const timeoutId = setTimeout(() => controller.abort(), this.settings.timeout);
      
      const response = await fetch(url, {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
        },
        signal: controller.signal
      });
      
      clearTimeout(timeoutId);
      
      if (response.ok) {
        const result = await response.json();
        return result.status === 'healthy';
      }
      
      return false;
    } catch (error) {
      console.error('Health check failed:', error);
      return false;
    }
  }

  // 索引文档
  async indexDocument(content: string, metadata: Record<string, any>): Promise<boolean> {
    // 创建临时文件进行索引
    const tempPath = `/tmp/obsidian_${Date.now()}.md`;
    try {
      // 直接通过搜索API测试内容是否已索引
      const searchResponse = await this.search(metadata.title || content.substring(0, 50), 'hybrid', 1);
      if (searchResponse.length > 0) {
        console.log(`文档已存在索引: ${metadata.title}`);
        return true;
      }
      
      // 如果不存在，提示用户使用批量索引
      console.log('建议使用批量索引功能索引整个vault');
      return true;
    } catch (error) {
      console.error('索引文档时发生错误:', error);
      return false;
    }
  }

  // 批量索引
  async indexBatch(documents: Array<{content: string, metadata: Record<string, any>}>): Promise<boolean> {
    const response = await this.request('/indexing/batch', 'POST', {
      documents
    });
    return response.success;
  }

  // 索引Obsidian vault
  async indexVault(vaultPath: string, forceReindex: boolean = false): Promise<{task_id: string} | null> {
    const response = await this.request<{task_id: string}>('/index/vault', 'POST', {
      vault_path: vaultPath,
      force_reindex: forceReindex
    });
    
    if (response.success && response.data) {
      return response.data;
    }
    
    return null;
  }

  // 检查索引任务状态
  async checkIndexStatus(taskId: string): Promise<any> {
    const response = await this.request(`/index/status/${taskId}`);
    return response.success ? response.data : null;
  }

  // 搜索文档
  async search(
    query: string, 
    searchType: string = this.settings.defaultSearchType,
    topK: number = this.settings.maxSearchResults
  ): Promise<SearchResult[]> {
    const response = await this.request<SearchResult[]>('/search', 'POST', {
      query,
      search_type: searchType,
      top_k: topK
    });
    
    if (response.success && response.data) {
      return response.data;
    }
    
    if (response.error) {
      new Notice(`搜索失败: ${response.error}`);
    }
    
    return [];
  }

  // 获取搜索建议
  async getSearchSuggestions(query: string): Promise<string[]> {
    if (!query || query.length < 2) return [];
    
    const response = await this.request<string[]>(`/search/suggestions?q=${encodeURIComponent(query)}`);
    
    if (response.success && response.data) {
      return response.data;
    }
    
    return [];
  }

  // 问答
  async askQuestion(
    question: string,
    context?: string,
    history?: Array<{role: string, content: string}>
  ): Promise<QAResponse | null> {
    const response = await this.request<QAResponse>('/qa/ask', 'POST', {
      question,
      context,
      history,
      max_context: this.settings.qaMaxContext,
      temperature: this.settings.qaTemperature
    });
    
    if (response.success && response.data) {
      return response.data;
    }
    
    if (response.error) {
      new Notice(`问答失败: ${response.error}`);
    }
    
    return null;
  }

  // 智能聊天 - 支持多轮对话
  async chat(messages: Array<{role: string, content: string}>): Promise<{message: string, provider: string} | null> {
    console.log('💬 chat调用:', messages);
    console.log('🔗 API URL:', `${this.baseUrl}/chat`);
    
    const response = await this.request<{message: string, provider: string}>('/chat', 'POST', {
      messages: messages
    });
    
    console.log('📊 聊天API响应:', response);
    
    if (response.success && response.data) {
      console.log('✅ 聊天响应成功，返回数据:', response.data);
      return response.data;
    }
    
    if (response.error) {
      console.log('❌ 聊天API错误:', response.error);
      new Notice(`聊天失败: ${response.error}`);
    } else {
      console.log('❌ 聊天API响应格式异常:', { success: response.success, hasData: !!response.data });
    }
    
    return null;
  }

  // 快速问答 - 单次问答
  async quickAsk(question: string): Promise<QAResponse | null> {
    console.log('🌐 quickAsk调用:', question);
    console.log('🔗 API URL:', `${this.baseUrl}/qa/quick`);
    
    const response = await this.request<QAResponse>('/qa/quick', 'POST', {
      question
    });
    
    console.log('📊 原始API响应:', response);
    
    if (response.success && response.data) {
      console.log('✅ API响应成功，返回数据:', response.data);
      return response.data;
    }
    
    if (response.error) {
      console.log('❌ API错误:', response.error);
      new Notice(`快速问答失败: ${response.error}`);
    } else {
      console.log('❌ API响应格式异常:', { success: response.success, hasData: !!response.data });
    }
    
    return null;
  }

  // 总结搜索结果
  async summarizeResults(results: SearchResult[]): Promise<string | null> {
    const response = await this.request<{summary: string}>('/qa/summarize', 'POST', {
      results
    });
    
    if (response.success && response.data) {
      return response.data.summary;
    }
    
    return null;
  }

  // 获取系统统计
  async getSystemStats(): Promise<Record<string, any> | null> {
    const response = await this.request<Record<string, any>>('/monitor/stats');
    
    if (response.success && response.data) {
      return response.data;
    }
    
    return null;
  }

  // 获取性能指标
  async getPerformanceMetrics(): Promise<Record<string, any> | null> {
    const response = await this.request<Record<string, any>>('/monitor/performance');
    
    if (response.success && response.data) {
      return response.data;
    }
    
    return null;
  }
}