import { Component, App, Modal, Setting, TextComponent, ButtonComponent } from 'obsidian';
import { BrainAPI } from '../services/BrainAPI';
import { BrainPluginSettings } from '../types/Settings';

export class ChatFloatingWindow extends Component {
  private app: App;
  private api: BrainAPI;
  private settings: BrainPluginSettings;
  private modal: ChatModal | null = null;
  private _closed: boolean = true;

  constructor(app: App, api: BrainAPI, settings: BrainPluginSettings) {
    super();
    this.app = app;
    this.api = api;
    this.settings = settings;
  }

  get closed(): boolean {
    return this._closed;
  }

  show(): void {
    if (this.modal) {
      this.modal.close();
    }
    
    this.modal = new ChatModal(this.app, this.api, this.settings, () => {
      this._closed = true;
    });
    this.modal.open();
    this._closed = false;
  }

  focus(): void {
    if (this.modal) {
      // 将焦点设置到聊天窗口
      const inputEl = this.modal.contentEl.querySelector('input') as HTMLInputElement;
      if (inputEl) {
        inputEl.focus();
      }
    }
  }

  close(): void {
    if (this.modal) {
      this.modal.close();
      this.modal = null;
    }
    this._closed = true;
  }

  onunload(): void {
    this.close();
  }
}

class ChatModal extends Modal {
  private api: BrainAPI;
  private settings: BrainPluginSettings;
  private onCloseCallback: () => void;
  private chatContainer!: HTMLElement;
  private inputEl!: TextComponent;
  private sendButton!: ButtonComponent;
  private conversationHistory: Array<{role: 'user' | 'assistant', content: string}> = [];

  constructor(app: App, api: BrainAPI, settings: BrainPluginSettings, onCloseCallback: () => void) {
    super(app);
    this.api = api;
    this.settings = settings;
    this.onCloseCallback = onCloseCallback;
  }

  onOpen(): void {
    const { contentEl } = this;
    contentEl.empty();
    contentEl.addClass('brain-chat-modal');

    // 标题
    const titleEl = contentEl.createEl('h2', {
      text: '🧠 Brain智能聊天',
      cls: 'brain-chat-title'
    });

    // 聊天容器
    this.chatContainer = contentEl.createDiv('brain-chat-container');
    this.chatContainer.style.cssText = `
      height: 400px;
      overflow-y: auto;
      border: 1px solid var(--background-modifier-border);
      border-radius: 4px;
      padding: 10px;
      margin-bottom: 10px;
      background: var(--background-primary-alt);
    `;

    // 输入区域
    const inputContainer = contentEl.createDiv('brain-chat-input-container');
    inputContainer.style.cssText = `
      display: flex;
      gap: 10px;
      align-items: center;
    `;

    // 输入框
    const inputSetting = new Setting(inputContainer);
    inputSetting.controlEl.style.cssText = 'flex: 1; margin: 0;';
    
    inputSetting.addText(text => {
      this.inputEl = text;
      text.setPlaceholder('请输入您的问题...')
        .onChange(() => {
          // 可以添加实时输入处理
        });
      
      // 监听回车键
      text.inputEl.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
          e.preventDefault();
          this.sendMessage();
        }
      });
      
      text.inputEl.style.cssText = `
        width: 100%;
        min-height: 40px;
        resize: vertical;
      `;
    });

    // 发送按钮
    inputSetting.addButton(btn => {
      this.sendButton = btn;
      btn.setButtonText('发送')
        .setCta()
        .onClick(() => this.sendMessage());
    });

    // 显示欢迎消息
    this.addMessage('assistant', '您好！我是Brain智能助手，有什么可以帮助您的吗？');

    // 聚焦到输入框
    setTimeout(() => {
      this.inputEl.inputEl.focus();
    }, 100);
  }

  private addMessage(role: 'user' | 'assistant', content: string): void {
    const timestamp = new Date();
    // this.messages.push({ role, content, timestamp });

    const messageEl = this.chatContainer.createDiv('brain-chat-message');
    messageEl.addClass(`brain-chat-message-${role}`);
    
    const messageHeader = messageEl.createDiv('brain-chat-message-header');
    const roleIcon = role === 'user' ? '👤' : '🧠';
    const roleName = role === 'user' ? '用户' : 'Brain助手';
    messageHeader.createSpan({ 
      text: `${roleIcon} ${roleName}`,
      cls: 'brain-chat-message-role'
    });
    
    messageHeader.createSpan({
      text: timestamp.toLocaleTimeString(),
      cls: 'brain-chat-message-time'
    });

    const messageContent = messageEl.createDiv('brain-chat-message-content');
    messageContent.setText(content);

    // 样式
    messageEl.style.cssText = `
      margin-bottom: 15px;
      padding: 10px;
      border-radius: 8px;
      background: ${role === 'user' ? 'var(--interactive-accent)' : 'var(--background-secondary)'};
      color: ${role === 'user' ? 'var(--text-on-accent)' : 'var(--text-normal)'};
    `;

    messageHeader.style.cssText = `
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 5px;
      font-size: 0.9em;
      opacity: 0.8;
    `;

    messageContent.style.cssText = `
      line-height: 1.4;
      white-space: pre-wrap;
    `;

    // 滚动到底部
    setTimeout(() => {
      this.chatContainer.scrollTop = this.chatContainer.scrollHeight;
    }, 50);
  }

  private async sendMessage(): Promise<void> {
    const message = this.inputEl.getValue().trim();
    if (!message) return;

    // 添加用户消息
    this.addMessage('user', message);
    this.conversationHistory.push({role: 'user', content: message});
    this.inputEl.setValue('');

    // 禁用输入
    this.inputEl.setDisabled(true);
    this.sendButton.setDisabled(true);
    this.sendButton.setButtonText('思考中...');

    try {
      console.log('💬 开始智能聊天，消息:', message);
      
      // 构建对话历史，包含系统提示
      const conversationMessages = [
        {
          role: 'system',
          content: this.settings.chatSystemPrompt || '你是用户的智能知识助手，可以基于用户的个人笔记库进行对话。'
        },
        // 添加历史消息
        ...this.conversationHistory.map(msg => ({
          role: msg.role,
          content: msg.content
        }))
      ];
      
      // 调用聊天API
      const response = await this.api.chat(conversationMessages);
      
      if (response && response.message) {
        this.addMessage('assistant', response.message);
        this.conversationHistory.push({role: 'assistant', content: response.message});
      } else {
        this.addMessage('assistant', '抱歉，我无法为您提供答案。请稍后重试。');
      }
    } catch (error) {
      console.error('❌ 聊天请求失败:', error);
      this.addMessage('assistant', `抱歉，发生了错误：${error}`);
    } finally {
      // 恢复输入
      this.inputEl.setDisabled(false);
      this.sendButton.setDisabled(false);
      this.sendButton.setButtonText('发送');
      this.inputEl.inputEl.focus();
    }
  }

  onClose(): void {
    this.onCloseCallback();
    const { contentEl } = this;
    contentEl.empty();
  }
}