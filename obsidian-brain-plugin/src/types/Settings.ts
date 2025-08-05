// 插件设置接口
export interface BrainPluginSettings {
  // Brain后端服务配置
  backendUrl: string;
  apiVersion: string;
  timeout: number;
  
  // AI配置
  llmProvider: 'deepseek' | 'openai' | 'qwen' | 'custom';
  openaiApiKey: string;
  deepseekApiKey: string;
  qwenApiKey: string;
  customApiKey: string;
  customApiUrl: string;
  
  // 系统提示词
  systemPrompt: string;
  chatSystemPrompt: string;
  qaSystemPrompt: string;
  
  // 文档处理设置
  chunkStrategy: 'sentence' | 'paragraph' | 'fixed' | 'semantic';
  chunkSize: number;
  chunkOverlap: number;
  
  // 检索设置  
  retrievalMode: 'dense' | 'sparse' | 'hybrid';
  retrievalTopK: number;
  rerankTopK: number;
  similarityThreshold: number;
  
  // UI设置
  showStatusBar: boolean;
  chatViewPosition: 'left' | 'right';
  
  // 搜索设置
  defaultSearchType: 'hybrid' | 'vector' | 'bm25' | 'graph';
  maxSearchResults: number;
  searchDebounceTime: number;
  
  // QA设置
  enableQA: boolean;
  qaMaxContext: number;
  qaTemperature: number;
  qaMaxTokens: number;
  
  // 对话设置
  chatMaxHistory: number;
  chatTemperature: number;
  chatMaxTokens: number;
  enableChatHistory: boolean;
  
  // 自动功能
  autoIndex: boolean;
  autoIndexDelay: number;
  
  // 快捷键
  searchHotkey: string;
  chatHotkey: string;
  qaHotkey: string;
}

// 默认设置
export const DEFAULT_SETTINGS: BrainPluginSettings = {
  backendUrl: 'http://localhost:8001',
  apiVersion: 'v1',
  timeout: 30000,
  
  // AI配置
  llmProvider: 'deepseek',
  openaiApiKey: '',
  deepseekApiKey: '',
  qwenApiKey: '',
  customApiKey: '',
  customApiUrl: '',
  
  // 系统提示词
  systemPrompt: '你是一个专业的知识助手，基于用户的笔记内容回答问题。请根据提供的文档内容进行准确、有帮助的回答。',
  chatSystemPrompt: '你是用户的智能知识助手，可以基于用户的个人笔记库进行对话。请保持友好、专业，并尽量引用具体的笔记内容来支持你的回答。',
  qaSystemPrompt: '你是一个问答专家，请基于提供的文档片段回答用户问题。如果文档中没有相关信息，请明确说明。回答要简洁、准确。',
  
  // 文档处理设置
  chunkStrategy: 'paragraph',
  chunkSize: 800,
  chunkOverlap: 100,
  
  // 检索设置
  retrievalMode: 'hybrid',
  retrievalTopK: 10,
  rerankTopK: 5,
  similarityThreshold: 0.7,
  
  // UI设置
  showStatusBar: true,
  chatViewPosition: 'right',
  
  // 搜索设置
  defaultSearchType: 'hybrid',
  maxSearchResults: 10,
  searchDebounceTime: 300,
  
  // QA设置
  enableQA: true,
  qaMaxContext: 5,
  qaTemperature: 0.1,
  qaMaxTokens: 1000,
  
  // 对话设置
  chatMaxHistory: 10,
  chatTemperature: 0.3,
  chatMaxTokens: 2000,
  enableChatHistory: true,
  
  // 自动功能
  autoIndex: true,
  autoIndexDelay: 2000,
  
  // 快捷键
  searchHotkey: 'Ctrl+Shift+B',
  chatHotkey: 'Ctrl+Shift+C',
  qaHotkey: 'Ctrl+Shift+Q'
};

// API响应类型
export interface SearchResult {
  id: string;
  title: string;
  content: string;
  score: number;
  source: string;
  metadata: Record<string, any>;
  highlights?: string[];
}

export interface QAResponse {
  question?: string;
  answer: string;
  sources: SearchResult[];
  provider?: string;
  reasoning_steps?: string[];
  confidence?: number;
  related_questions?: string[];
  processing_time?: number;
}

export interface ApiResponse<T> {
  success: boolean;
  data?: T;
  error?: string;
  message?: string;
}