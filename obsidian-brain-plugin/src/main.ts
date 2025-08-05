import { Plugin, TFile, TAbstractFile, Notice, WorkspaceLeaf, Modal, App, Setting, Editor, MarkdownView } from 'obsidian';
import { BrainPluginSettings, DEFAULT_SETTINGS } from './types/Settings';
import { BrainAPI } from './services/BrainAPI';
import { BrainStatusBar } from './ui/StatusBar';
import { BrainSettingTab } from './settings/SettingTab';
import { ChatFloatingWindow } from './ui/ChatFloatingWindow';
import { QuickAskModal } from './ui/QuickAskModal';

export default class BrainPlugin extends Plugin {
  settings!: BrainPluginSettings;
  api!: BrainAPI;
  statusBar!: BrainStatusBar;
  
  // 文件修改监听
  private fileModificationQueue: Map<string, NodeJS.Timeout> = new Map();

  async onload() {
    console.log('Brain插件加载中...');

    // 加载设置
    await this.loadSettings();

    // 初始化API服务
    this.api = new BrainAPI(this.settings);

    // 初始化状态栏
    if (this.settings.showStatusBar) {
      this.statusBar = new BrainStatusBar(this, this.api);
      this.addChild(this.statusBar);
    }

    // 添加设置页面
    this.addSettingTab(new BrainSettingTab(this.app, this));

    // 添加侧边栏悬浮球图标
    this.addRibbonIcon('brain-circuit', 'Brain智能助手', () => {
      this.openChat();
    });

    // 注册命令
    this.registerCommands();

    // 注册事件监听
    this.registerEventListeners();

    // 检查后端连接
    this.checkBackendConnection();

    console.log('Brain插件加载完成');
  }



  onunload() {
    console.log('Brain插件卸载中...');
    
    // 清理聊天窗口
    if (this.chatWindow) {
      this.chatWindow.onunload();
      this.chatWindow = undefined;
    }
    
    // 清理文件修改队列
    this.fileModificationQueue.forEach(timeout => clearTimeout(timeout));
    this.fileModificationQueue.clear();
    
    console.log('Brain插件卸载完成');
  }

  // 加载设置
  async loadSettings() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS, await this.loadData());
  }

  // 保存设置
  async saveSettings() {
    await this.saveData(this.settings);
    
    // 更新API设置
    if (this.api) {
      this.api.updateSettings(this.settings);
    }
  }

  // 重置设置
  async resetSettings() {
    this.settings = Object.assign({}, DEFAULT_SETTINGS);
    await this.saveSettings();
  }

  // 注册命令
  private registerCommands() {
    // 搜索命令
    this.addCommand({
      id: 'brain-search',
      name: '打开Brain搜索',
      callback: () => {
        this.openSearch();
      },
      hotkeys: [{ modifiers: ['Ctrl', 'Shift'], key: 'b' }]
    });

    // 快速问答命令
    this.addCommand({
      id: 'brain-quick-ask',
      name: 'Brain快速问答',
      callback: () => {
        this.showQuickAsk();
      },
      hotkeys: [{ modifiers: ['Ctrl', 'Shift'], key: 'Q' }]
    });

    // 索引当前文件
    this.addCommand({
      id: 'brain-index-current-file',
      name: '索引当前文件到Brain',
      editorCallback: () => {
        this.indexCurrentFile();
      }
    });

    // 索引整个库
    this.addCommand({
      id: 'brain-index-vault',
      name: '索引整个库到Brain',
      callback: () => {
        this.indexVault();
      }
    });

    // 检查连接状态
    this.addCommand({
      id: 'brain-check-connection',
      name: '检查Brain连接状态',
      callback: () => {
        this.checkBackendConnection();
      }
    });

    // 打开聊天界面
    this.addCommand({
      id: 'brain-open-chat',
      name: 'Brain智能聊天',
      callback: () => {
        this.openChat();
      },
      hotkeys: [{ modifiers: ['Ctrl', 'Shift'], key: 'C' }]
    });
  }

  // 注册事件监听
  private registerEventListeners() {
    // 监听文件修改
    if (this.settings.autoIndex) {
      this.registerEvent(
        this.app.vault.on('modify', (file: TAbstractFile) => {
          if (file instanceof TFile) {
            this.onFileModified(file);
          }
        })
      );

      this.registerEvent(
        this.app.vault.on('create', (file: TAbstractFile) => {
          if (file instanceof TFile) {
            this.onFileCreated(file);
          }
        })
      );
    }

    // 监听文件删除（从索引中移除）
    this.registerEvent(
      this.app.vault.on('delete', (file: TAbstractFile) => {
        if (file instanceof TFile) {
          this.onFileDeleted(file);
        }
      })
    );
  }

  // 文件修改事件
  private onFileModified(file: TFile) {
    if (file.extension !== 'md') return;
    
    // 清除之前的定时器
    const existingTimeout = this.fileModificationQueue.get(file.path);
    if (existingTimeout) {
      clearTimeout(existingTimeout);
    }

    // 设置新的定时器
    const timeout = setTimeout(() => {
      this.indexFile(file);
      this.fileModificationQueue.delete(file.path);
    }, this.settings.autoIndexDelay);

    this.fileModificationQueue.set(file.path, timeout);
  }

  // 文件创建事件
  private onFileCreated(file: TFile) {
    if (file.extension !== 'md') return;
    
    // 延迟索引新文件
    setTimeout(() => {
      this.indexFile(file);
    }, this.settings.autoIndexDelay);
  }

  // 文件删除事件
  private onFileDeleted(file: TFile) {
    if (file.extension !== 'md') return;
    
    // TODO: 实现从索引中删除文件的功能
    console.log(`文件已删除，需要从索引中移除: ${file.path}`);
  }

  // 检查后端连接
  private async checkBackendConnection() {
    try {
      const isConnected = await this.api.checkHealth();
      
      if (this.statusBar) {
        this.statusBar.checkConnection();
      }
      
      if (!isConnected) {
        new Notice('⚠️ 无法连接到Brain后端服务，请检查设置');
      }
    } catch (error) {
      console.error('检查Brain连接失败:', error);
    }
  }

  // 打开搜索
  private openSearch() {
    // TODO: 实现搜索界面
    const searchQuery = prompt('请输入搜索关键词:');
    if (searchQuery) {
      this.performSearch(searchQuery);
    }
  }

  // 执行搜索
  private async performSearch(query: string) {
    try {
      const results = await this.api.search(query);
      
      if (results.length === 0) {
        new Notice('没有找到相关结果');
        return;
      }

      // TODO: 显示搜索结果界面
      console.log('搜索结果:', results);
      new Notice(`找到 ${results.length} 个相关结果`);
      
    } catch (error) {
      new Notice(`搜索失败: ${error}`);
      console.error('搜索失败:', error);
    }
  }

  // 打开聊天界面
  private openChat() {
    // 如果已有聊天窗口且未关闭，则聚焦
    if (this.chatWindow && !this.chatWindow.closed) {
      this.chatWindow.focus();
      return;
    }
    
    // 清理任何现有的chatWindow实例
    if (this.chatWindow) {
      this.chatWindow.onunload();
      this.chatWindow = undefined;
    }
    
    // 创建新的聊天窗口
    this.chatWindow = new ChatFloatingWindow(this.app, this.api, this.settings);
    this.chatWindow.show();
  }

  private chatWindow?: ChatFloatingWindow;

  // 显示快速问答
  private showQuickAsk() {
    new QuickAskModal(this.app, (question) => {
      this.performQuickAsk(question);
    }).open();
  }

  // 执行快速问答
  private async performQuickAsk(question: string) {
    try {
      new Notice('正在思考中...');
      const response = await this.api.quickAsk(question);
      if (response) {
        const view = this.app.workspace.getActiveViewOfType(MarkdownView);
        if (view) {
          const editor = view.editor;
          const answerBlock = `\n\n---\n**Brain 快速问答：**\n> ${response.answer.replace(/\n/g, '\n> ')}\n\n---\n\n`;
          editor.replaceSelection(answerBlock);
        } else {
          new Notice(`${response.answer}`, 10000);
        }
      } else {
        new Notice('无法获取回答，请稍后重试');
      }
    } catch (error) {
      new Notice(`问答失败: ${error}`);
      console.error('问答失败:', error);
    }
  }

  // 索引当前文件
  private async indexCurrentFile() {
    const activeFile = this.app.workspace.getActiveFile();
    
    if (!activeFile || activeFile.extension !== 'md') {
      new Notice('请先打开一个Markdown文件');
      return;
    }

    await this.indexFile(activeFile);
  }

  // 索引单个文件
  private async indexFile(file: TFile) {
    try {
      const content = await this.app.vault.read(file);
      
      const metadata = {
        title: file.basename,
        path: file.path,
        created: file.stat.ctime,
        modified: file.stat.mtime,
        size: file.stat.size,
        tags: this.extractTags(content),
        links: this.extractLinks(content)
      };

      const success = await this.api.indexDocument(content, metadata);
      
      if (success) {
        console.log(`文件索引成功: ${file.path}`);
      } else {
        console.error(`文件索引失败: ${file.path}`);
      }
      
    } catch (error) {
      console.error(`索引文件失败 [${file.path}]:`, error);
      new Notice(`索引文件失败: ${file.basename}`);
    }
  }

  // 索引整个库
  async indexVault() {
    try {
      new Notice('开始索引库...');
      
      // 获取vault的绝对路径
      const vaultPath = (this.app.vault.adapter as any).path || (this.app.vault.adapter as any).basePath;
      console.log('Vault路径:', vaultPath);
      
      if (!vaultPath) {
        new Notice('❌ 无法获取vault路径');
        return;
      }

      // 调用后端API进行批量索引
      const result = await this.api.indexVault(vaultPath, true);
      
      if (result && result.task_id) {
        new Notice(`索引任务已启动，任务ID: ${result.task_id}`);
        
        // 监控任务进度
        this.monitorIndexTask(result.task_id);
      } else {
        new Notice('❌ 启动索引任务失败');
      }
      
    } catch (error) {
      new Notice(`❌ 库索引失败: ${error}`);
      console.error('库索引失败:', error);
    }
  }

  // 监控索引任务进度
  private async monitorIndexTask(taskId: string) {
    const checkStatus = async () => {
      try {
        const status = await this.api.checkIndexStatus(taskId);
        if (status) {
          if (status.status === 'completed') {
            new Notice(`✅ 库索引完成！处理了 ${status.processed_files} 个文件`);
            return;
          } else if (status.status === 'running') {
            new Notice(`索引进度: ${status.processed_files}/${status.total_files}`);
            setTimeout(checkStatus, 2000); // 2秒后再次检查
          } else if (status.status === 'failed') {
            new Notice('❌ 索引任务失败');
            return;
          }
        }
      } catch (error) {
        console.error('检查索引状态失败:', error);
      }
    };
    
    setTimeout(checkStatus, 1000); // 1秒后开始检查
  }

  // 提取标签
  private extractTags(content: string): string[] {
    const tagRegex = /#([a-zA-Z0-9_\u4e00-\u9fa5-]+)/g;
    const tags: string[] = [];
    let match;

    while ((match = tagRegex.exec(content)) !== null) {
      tags.push(match[1]);
    }

    return [...new Set(tags)]; // 去重
  }

  // 提取链接
  private extractLinks(content: string): string[] {
    const linkRegex = /\[\[([^\]]+)\]\]/g;
    const links: string[] = [];
    let match;

    while ((match = linkRegex.exec(content)) !== null) {
      links.push(match[1]);
    }

    return [...new Set(links)]; // 去重
  }
}
