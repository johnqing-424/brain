import { App, PluginSettingTab, Setting, Notice } from 'obsidian';
import BrainPlugin from '../main';
import { BrainPluginSettings } from '../types/Settings';

export class BrainSettingTab extends PluginSettingTab {
  plugin: BrainPlugin;

  constructor(app: App, plugin: BrainPlugin) {
    super(app, plugin);
    this.plugin = plugin;
  }

  display(): void {
    const { containerEl } = this;
    containerEl.empty();

    // 标题
    containerEl.createEl('h1', { text: 'Brain智能知识管理设置' });

    // 连接状态
    this.addConnectionStatus(containerEl);

    // 后端服务设置
    this.addBackendSettings(containerEl);

    // AI配置设置
    this.addAISettings(containerEl);

    // 系统提示词设置
    this.addPromptSettings(containerEl);

    // 文档处理设置
    this.addDocumentSettings(containerEl);

    // 检索设置
    this.addRetrievalSettings(containerEl);

    // 搜索设置
    this.addSearchSettings(containerEl);

    // 问答设置
    this.addQASettings(containerEl);

    // 对话设置
    this.addChatSettings(containerEl);

    // UI设置
    this.addUISettings(containerEl);

    // 自动化设置
    this.addAutomationSettings(containerEl);

    // 快捷键设置
    this.addHotkeySettings(containerEl);

    // 操作按钮
    this.addActionButtons(containerEl);
  }

  // 连接状态
  private addConnectionStatus(containerEl: HTMLElement) {
    const statusDiv = containerEl.createDiv('brain-connection-status');
    statusDiv.createEl('h2', { text: '连接状态' });
    
    const statusEl = statusDiv.createDiv('brain-status-display');
    
    // 异步检查连接状态
    this.checkConnectionStatus(statusEl);
  }

  private async checkConnectionStatus(statusEl: HTMLElement) {
    statusEl.setText('检查中...');
    
    try {
      const isConnected = await this.plugin.api.checkHealth();
      const icon = isConnected ? '✅' : '❌';
      const text = isConnected ? '已连接' : '未连接';
      const className = isConnected ? 'connected' : 'disconnected';
      
      statusEl.empty();
      statusEl.addClass(`brain-status-${className}`);
      statusEl.createSpan({ text: `${icon} ${text}` });
      
      if (!isConnected) {
        statusEl.createEl('p', { 
          text: '无法连接到Brain后端服务，请检查服务是否运行及配置是否正确',
          cls: 'brain-error-hint'
        });
      }
    } catch (error) {
      statusEl.setText('❌ 检查失败');
    }
  }

  // 后端服务设置
  private addBackendSettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '后端服务设置' });

    new Setting(containerEl)
      .setName('服务地址')
      .setDesc('Brain后端服务的URL地址')
      .addText(text => text
        .setPlaceholder('http://localhost:8001')
        .setValue(this.plugin.settings.backendUrl)
        .onChange(async (value) => {
          this.plugin.settings.backendUrl = value;
          await this.plugin.saveSettings();
          this.plugin.api.updateSettings(this.plugin.settings);
        }));

    new Setting(containerEl)
      .setName('API版本')
      .setDesc('使用的API版本')
      .addDropdown(dropdown => dropdown
        .addOption('v1', 'v1')
        .setValue(this.plugin.settings.apiVersion)
        .onChange(async (value) => {
          this.plugin.settings.apiVersion = value;
          await this.plugin.saveSettings();
          this.plugin.api.updateSettings(this.plugin.settings);
        }));

    new Setting(containerEl)
      .setName('请求超时时间')
      .setDesc('API请求的超时时间（毫秒）')
      .addSlider(slider => slider
        .setLimits(1000, 30000, 1000)
        .setValue(this.plugin.settings.timeout)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.timeout = value;
          await this.plugin.saveSettings();
          this.plugin.api.updateSettings(this.plugin.settings);
        }));
  }

  // 搜索设置
  private addSearchSettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '搜索设置' });

    new Setting(containerEl)
      .setName('默认搜索类型')
      .setDesc('选择默认使用的搜索方式')
      .addDropdown(dropdown => dropdown
        .addOption('hybrid', '混合搜索')
        .addOption('vector', '向量搜索')
        .addOption('bm25', 'BM25搜索')
        .addOption('graph', '图谱搜索')
        .setValue(this.plugin.settings.defaultSearchType)
        .onChange(async (value: any) => {
          this.plugin.settings.defaultSearchType = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('搜索结果数量')
      .setDesc('每次搜索返回的最大结果数')
      .addSlider(slider => slider
        .setLimits(5, 50, 5)
        .setValue(this.plugin.settings.maxSearchResults)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.maxSearchResults = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('搜索防抖时间')
      .setDesc('输入后延迟搜索的时间（毫秒）')
      .addSlider(slider => slider
        .setLimits(100, 1000, 50)
        .setValue(this.plugin.settings.searchDebounceTime)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.searchDebounceTime = value;
          await this.plugin.saveSettings();
        }));
  }

  // 问答设置
  private addQASettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '问答设置' });

    new Setting(containerEl)
      .setName('启用问答功能')
      .setDesc('是否启用AI问答功能')
      .addToggle(toggle => toggle
        .setValue(this.plugin.settings.enableQA)
        .onChange(async (value) => {
          this.plugin.settings.enableQA = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('最大上下文数量')
      .setDesc('问答时使用的最大上下文文档数')
      .addSlider(slider => slider
        .setLimits(1, 10, 1)
        .setValue(this.plugin.settings.qaMaxContext)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.qaMaxContext = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('回答温度')
      .setDesc('控制AI回答的创造性（0-1，越高越有创造性）')
      .addSlider(slider => slider
        .setLimits(0, 1, 0.1)
        .setValue(this.plugin.settings.qaTemperature)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.qaTemperature = value;
          await this.plugin.saveSettings();
        }));
  }

  // UI设置
  private addUISettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: 'UI设置' });

    new Setting(containerEl)
      .setName('显示状态栏')
      .setDesc('在状态栏显示Brain连接状态')
      .addToggle(toggle => toggle
        .setValue(this.plugin.settings.showStatusBar)
        .onChange(async (value) => {
          this.plugin.settings.showStatusBar = value;
          await this.plugin.saveSettings();
          
          // 立即更新状态栏显示
          if (value) {
            this.plugin.statusBar.load();
          } else {
            this.plugin.statusBar.unload();
          }
        }));

    new Setting(containerEl)
      .setName('聊天面板位置')
      .setDesc('选择聊天面板在侧边栏的位置')
      .addDropdown(dropdown => dropdown
        .addOption('left', '左侧')
        .addOption('right', '右侧')
        .setValue(this.plugin.settings.chatViewPosition)
        .onChange(async (value: any) => {
          this.plugin.settings.chatViewPosition = value;
          await this.plugin.saveSettings();
        }));
  }

  // 自动化设置
  private addAutomationSettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '自动化设置' });

    new Setting(containerEl)
      .setName('自动索引')
      .setDesc('文件修改后自动索引到Brain系统')
      .addToggle(toggle => toggle
        .setValue(this.plugin.settings.autoIndex)
        .onChange(async (value) => {
          this.plugin.settings.autoIndex = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('自动索引延迟')
      .setDesc('文件修改后延迟多长时间开始索引（毫秒）')
      .addSlider(slider => slider
        .setLimits(500, 10000, 500)
        .setValue(this.plugin.settings.autoIndexDelay)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.autoIndexDelay = value;
          await this.plugin.saveSettings();
        }));
  }

  // 快捷键设置
  private addHotkeySettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '快捷键设置' });
    
    containerEl.createEl('p', { 
      text: '快捷键可以在Obsidian的快捷键设置中进行自定义配置',
      cls: 'setting-item-description'
    });

    // 显示当前快捷键
    const hotkeyList = containerEl.createDiv('brain-hotkey-list');
    
    const hotkeys = [
      { name: '打开搜索', key: this.plugin.settings.searchHotkey },
      { name: '打开聊天', key: this.plugin.settings.chatHotkey },
      { name: '快速问答', key: this.plugin.settings.qaHotkey }
    ];

    hotkeys.forEach(hotkey => {
      const item = hotkeyList.createDiv('brain-hotkey-item');
      item.createSpan({ text: hotkey.name, cls: 'brain-hotkey-name' });
      item.createSpan({ text: hotkey.key, cls: 'brain-hotkey-key' });
    });
  }

  // 操作按钮
  private addActionButtons(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '操作' });

    new Setting(containerEl)
      .setName('测试连接')
      .setDesc('测试与Brain后端服务的连接')
      .addButton(button => button
        .setButtonText('测试连接')
        .setCta()
        .onClick(async () => {
          button.setButtonText('测试中...');
          try {
            const isConnected = await this.plugin.api.checkHealth();
            if (isConnected) {
              new Notice('✅ 连接成功！');
            } else {
              new Notice('❌ 连接失败，请检查后端服务');
            }
          } catch (error) {
            new Notice(`❌ 连接测试失败: ${error}`);
          } finally {
            button.setButtonText('测试连接');
          }
        }));

    new Setting(containerEl)
      .setName('重新索引库')
      .setDesc('重新索引当前库的所有Markdown文件到Brain系统')
      .addButton(button => button
        .setButtonText('开始索引')
        .setWarning()
        .onClick(async () => {
          button.setButtonText('索引中...');
          try {
            await this.plugin.indexVault();
            new Notice('✅ 库索引完成！');
          } catch (error) {
            new Notice(`❌ 索引失败: ${error}`);
          } finally {
            button.setButtonText('开始索引');
          }
        }));

    new Setting(containerEl)
      .setName('重置设置')
      .setDesc('将所有设置恢复为默认值')
      .addButton(button => button
        .setButtonText('重置设置')
        .setWarning()
        .onClick(async () => {
          button.setButtonText('重置中...');
          try {
            await this.plugin.resetSettings();
            this.display(); // 重新显示设置页面
            new Notice('✅ 设置已重置！');
          } catch (error) {
            new Notice(`❌ 重置失败: ${error}`);
          } finally {
            button.setButtonText('重置设置');
          }
        }));
  }

  // AI配置设置
  private addAISettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: 'AI配置' });

    new Setting(containerEl)
      .setName('LLM提供商')
      .setDesc('选择使用的大语言模型服务商')
      .addDropdown(dropdown => dropdown
        .addOption('deepseek', 'DeepSeek')
        .addOption('openai', 'OpenAI')
        .addOption('qwen', 'Qwen')
        .addOption('custom', '自定义')
        .setValue(this.plugin.settings.llmProvider)
        .onChange(async (value: any) => {
          this.plugin.settings.llmProvider = value;
          await this.plugin.saveSettings();
          this.display(); // 重新渲染以显示相应的API Key设置
        }));

    // 根据选择的提供商显示相应的API Key设置
    if (this.plugin.settings.llmProvider === 'openai') {
      new Setting(containerEl)
        .setName('OpenAI API Key')
        .setDesc('输入你的OpenAI API密钥')
        .addText(text => text
          .setPlaceholder('sk-...')
          .setValue(this.plugin.settings.openaiApiKey)
          .onChange(async (value) => {
            this.plugin.settings.openaiApiKey = value;
            await this.plugin.saveSettings();
          }));
    }

    if (this.plugin.settings.llmProvider === 'deepseek') {
      new Setting(containerEl)
        .setName('DeepSeek API Key')
        .setDesc('输入你的DeepSeek API密钥')
        .addText(text => text
          .setPlaceholder('sk-...')
          .setValue(this.plugin.settings.deepseekApiKey)
          .onChange(async (value) => {
            this.plugin.settings.deepseekApiKey = value;
            await this.plugin.saveSettings();
          }));
    }

    if (this.plugin.settings.llmProvider === 'qwen') {
      new Setting(containerEl)
        .setName('Qwen API Key')
        .setDesc('输入你的通义千问API密钥')
        .addText(text => text
          .setPlaceholder('sk-...')
          .setValue(this.plugin.settings.qwenApiKey)
          .onChange(async (value) => {
            this.plugin.settings.qwenApiKey = value;
            await this.plugin.saveSettings();
          }));
    }

    if (this.plugin.settings.llmProvider === 'custom') {
      new Setting(containerEl)
        .setName('自定义API URL')
        .setDesc('输入自定义模型的API地址')
        .addText(text => text
          .setPlaceholder('https://api.example.com/v1/chat/completions')
          .setValue(this.plugin.settings.customApiUrl)
          .onChange(async (value) => {
            this.plugin.settings.customApiUrl = value;
            await this.plugin.saveSettings();
          }));

      new Setting(containerEl)
        .setName('自定义API Key')
        .setDesc('输入自定义模型的API密钥')
        .addText(text => text
          .setPlaceholder('your-api-key')
          .setValue(this.plugin.settings.customApiKey)
          .onChange(async (value) => {
            this.plugin.settings.customApiKey = value;
            await this.plugin.saveSettings();
          }));
    }
  }

  // 系统提示词设置
  private addPromptSettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '系统提示词设置' });

    new Setting(containerEl)
      .setName('通用系统提示词')
      .setDesc('定义AI助手的基本行为和角色')
      .addTextArea(text => text
        .setPlaceholder('你是一个专业的知识助手...')
        .setValue(this.plugin.settings.systemPrompt)
        .onChange(async (value) => {
          this.plugin.settings.systemPrompt = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('聊天系统提示词')
      .setDesc('定义聊天模式下AI的行为特征')
      .addTextArea(text => text
        .setPlaceholder('你是用户的智能知识助手...')
        .setValue(this.plugin.settings.chatSystemPrompt)
        .onChange(async (value) => {
          this.plugin.settings.chatSystemPrompt = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('问答系统提示词')
      .setDesc('定义问答模式下AI的回答风格')
      .addTextArea(text => text
        .setPlaceholder('你是一个问答专家...')
        .setValue(this.plugin.settings.qaSystemPrompt)
        .onChange(async (value) => {
          this.plugin.settings.qaSystemPrompt = value;
          await this.plugin.saveSettings();
        }));
  }

  // 文档处理设置
  private addDocumentSettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '文档处理设置' });

    new Setting(containerEl)
      .setName('分块策略')
      .setDesc('选择文档切分的方法')
      .addDropdown(dropdown => dropdown
        .addOption('sentence', '按句子分割')
        .addOption('paragraph', '按段落分割')
        .addOption('fixed', '固定长度分割')
        .addOption('semantic', '语义分割')
        .setValue(this.plugin.settings.chunkStrategy)
        .onChange(async (value: any) => {
          this.plugin.settings.chunkStrategy = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('分块大小')
      .setDesc('每个文档块的字符数（适用于固定长度分割）')
      .addSlider(slider => slider
        .setLimits(200, 2000, 100)
        .setValue(this.plugin.settings.chunkSize)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.chunkSize = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('分块重叠')
      .setDesc('相邻文档块之间的重叠字符数')
      .addSlider(slider => slider
        .setLimits(0, 500, 25)
        .setValue(this.plugin.settings.chunkOverlap)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.chunkOverlap = value;
          await this.plugin.saveSettings();
        }));
  }

  // 检索设置
  private addRetrievalSettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '检索设置' });

    new Setting(containerEl)
      .setName('检索模式')
      .setDesc('选择检索方式')
      .addDropdown(dropdown => dropdown
        .addOption('dense', '密集检索')
        .addOption('sparse', '稀疏检索')
        .addOption('hybrid', '混合检索')
        .setValue(this.plugin.settings.retrievalMode)
        .onChange(async (value: any) => {
          this.plugin.settings.retrievalMode = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('检索Top-K')
      .setDesc('初始检索返回的文档数量')
      .addSlider(slider => slider
        .setLimits(5, 50, 5)
        .setValue(this.plugin.settings.retrievalTopK)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.retrievalTopK = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('重排序Top-K')
      .setDesc('重排序后保留的文档数量')
      .addSlider(slider => slider
        .setLimits(3, 20, 1)
        .setValue(this.plugin.settings.rerankTopK)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.rerankTopK = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('相似度阈值')
      .setDesc('文档相似度的最低阈值（0-1）')
      .addSlider(slider => slider
        .setLimits(0.3, 1.0, 0.05)
        .setValue(this.plugin.settings.similarityThreshold)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.similarityThreshold = value;
          await this.plugin.saveSettings();
        }));
  }

  // 对话设置
  private addChatSettings(containerEl: HTMLElement) {
    containerEl.createEl('h2', { text: '对话设置' });

    new Setting(containerEl)
      .setName('启用聊天历史')
      .setDesc('是否保持对话上下文')
      .addToggle(toggle => toggle
        .setValue(this.plugin.settings.enableChatHistory)
        .onChange(async (value) => {
          this.plugin.settings.enableChatHistory = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('最大聊天历史')
      .setDesc('保持的对话轮数')
      .addSlider(slider => slider
        .setLimits(2, 20, 2)
        .setValue(this.plugin.settings.chatMaxHistory)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.chatMaxHistory = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('聊天温度')
      .setDesc('控制回答的创造性（0-1）')
      .addSlider(slider => slider
        .setLimits(0, 1, 0.1)
        .setValue(this.plugin.settings.chatTemperature)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.chatTemperature = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('聊天最大Token数')
      .setDesc('单次回答的最大长度')
      .addSlider(slider => slider
        .setLimits(500, 4000, 250)
        .setValue(this.plugin.settings.chatMaxTokens)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.chatMaxTokens = value;
          await this.plugin.saveSettings();
        }));

    new Setting(containerEl)
      .setName('问答最大Token数')
      .setDesc('问答模式的最大回答长度')
      .addSlider(slider => slider
        .setLimits(200, 2000, 100)
        .setValue(this.plugin.settings.qaMaxTokens)
        .setDynamicTooltip()
        .onChange(async (value) => {
          this.plugin.settings.qaMaxTokens = value;
          await this.plugin.saveSettings();
        }));
  }
}