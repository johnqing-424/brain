import { Component, Plugin } from 'obsidian';
import { BrainAPI } from '../services/BrainAPI';

export class BrainStatusBar extends Component {
  private statusBarEl: HTMLElement;
  private plugin: Plugin;
  private api: BrainAPI;
  private isConnected: boolean = false;
  private intervalId: number | null = null;

  constructor(plugin: Plugin, api: BrainAPI) {
    super();
    this.plugin = plugin;
    this.api = api;
    this.statusBarEl = this.plugin.addStatusBarItem();
    this.statusBarEl.addClass('brain-status-bar');
  }

  onload() {
    this.updateStatus();
    this.startHealthCheck();
    
    // 点击状态栏显示详细信息
    this.statusBarEl.addEventListener('click', () => {
      this.showStatusModal();
    });
  }

  onunload() {
    this.stopHealthCheck();
    this.statusBarEl.remove();
  }

  // 开始健康检查
  private startHealthCheck() {
    this.intervalId = window.setInterval(async () => {
      const wasConnected = this.isConnected;
      this.isConnected = await this.api.checkHealth();
      
      if (wasConnected !== this.isConnected) {
        this.updateStatus();
      }
    }, 10000); // 每10秒检查一次
  }

  // 停止健康检查
  private stopHealthCheck() {
    if (this.intervalId) {
      window.clearInterval(this.intervalId);
      this.intervalId = null;
    }
  }

  // 更新状态显示
  private updateStatus() {
    const icon = this.isConnected ? '🧠' : '🔴';
    const status = this.isConnected ? '已连接' : '未连接';
    const className = this.isConnected ? 'brain-connected' : 'brain-disconnected';
    
    this.statusBarEl.setText(`${icon} Brain ${status}`);
    this.statusBarEl.className = `brain-status-bar ${className}`;
    this.statusBarEl.title = `Brain智能系统 - ${status}`;
  }

  // 手动检查连接
  async checkConnection(): Promise<boolean> {
    this.isConnected = await this.api.checkHealth();
    this.updateStatus();
    return this.isConnected;
  }

  // 显示状态详情模态框
  private async showStatusModal() {
    const { Modal, Setting } = await import('obsidian');
    
    class StatusModal extends Modal {
      private api: BrainAPI;
      private isConnected: boolean;

      constructor(app: any, api: BrainAPI, isConnected: boolean) {
        super(app);
        this.api = api;
        this.isConnected = isConnected;
      }

      onOpen() {
        const { contentEl } = this;
        contentEl.empty();
        
        contentEl.createEl('h2', { text: 'Brain系统状态' });
        
        // 连接状态
        const statusDiv = contentEl.createDiv('brain-status-info');
        const statusIcon = this.isConnected ? '✅' : '❌';
        const statusText = this.isConnected ? '已连接' : '未连接';
        statusDiv.createEl('p', { 
          text: `${statusIcon} 连接状态: ${statusText}`,
          cls: this.isConnected ? 'brain-status-connected' : 'brain-status-disconnected'
        });

        // 如果已连接，显示系统信息
        if (this.isConnected) {
          this.loadSystemInfo(contentEl);
        } else {
          const helpDiv = contentEl.createDiv('brain-status-help');
          helpDiv.createEl('p', { text: '无法连接到Brain后端服务' });
          helpDiv.createEl('p', { text: '请检查:' });
          const ul = helpDiv.createEl('ul');
          ul.createEl('li', { text: '后端服务是否已启动' });
          ul.createEl('li', { text: '网络连接是否正常' });
          ul.createEl('li', { text: '插件设置中的服务地址是否正确' });
        }

        // 操作按钮
        const buttonDiv = contentEl.createDiv('brain-status-buttons');
        
        new Setting(buttonDiv)
          .addButton(btn => btn
            .setButtonText('重新检查')
            .setCta()
            .onClick(async () => {
              btn.setButtonText('检查中...');
              const connected = await this.api.checkHealth();
              this.isConnected = connected;
              this.close();
              // 重新打开模态框显示更新的状态
              new StatusModal(this.app, this.api, connected).open();
            })
          )
          .addButton(btn => btn
            .setButtonText('插件设置')
            .onClick(() => {
              this.close();
              // 打开插件设置
              (this.app as any).setting.open();
              (this.app as any).setting.openTabById('brain-plugin');
            })
          );
      }

      // 加载系统信息
      private async loadSystemInfo(contentEl: HTMLElement) {
        const infoDiv = contentEl.createDiv('brain-system-info');
        infoDiv.createEl('h3', { text: '系统信息' });
        
        try {
          const stats = await this.api.getSystemStats();
          const metrics = await this.api.getPerformanceMetrics();
          
          if (stats) {
            const statsTable = infoDiv.createEl('table', { cls: 'brain-stats-table' });
            
            Object.entries(stats).forEach(([key, value]) => {
              const row = statsTable.createEl('tr');
              row.createEl('td', { text: key });
              row.createEl('td', { text: String(value) });
            });
          }
          
          if (metrics) {
            infoDiv.createEl('h4', { text: '性能指标' });
            const metricsDiv = infoDiv.createDiv('brain-metrics');
            
            Object.entries(metrics).forEach(([key, value]) => {
              const metricEl = metricsDiv.createDiv('brain-metric-item');
              metricEl.createEl('span', { text: `${key}: `, cls: 'brain-metric-label' });
              metricEl.createEl('span', { text: String(value), cls: 'brain-metric-value' });
            });
          }
        } catch (error) {
          infoDiv.createEl('p', { 
            text: '获取系统信息失败',
            cls: 'brain-error'
          });
        }
      }

      onClose() {
        const { contentEl } = this;
        contentEl.empty();
      }
    }

    new StatusModal(this.plugin.app, this.api, this.isConnected).open();
  }
}