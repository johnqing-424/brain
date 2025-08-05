#!/usr/bin/env python3
"""
私人大脑系统验证脚本
验证系统完整性、配置正确性和基础功能
"""

import os
import sys
import json
import asyncio
import subprocess
import aiohttp
from pathlib import Path
from typing import Dict, List, Tuple, Any

class SystemVerifier:
    """系统验证器"""
    
    def __init__(self):
        self.project_root = Path(__file__).parent
        self.backend_path = self.project_root / "backend"
        self.plugin_path = self.project_root / "plugin"
        self.results = []
        
    def log_result(self, category: str, test_name: str, status: str, message: str = ""):
        """记录验证结果"""
        result = {
            "category": category,
            "test": test_name,
            "status": status,  # ✅ ❌ ⚠️
            "message": message
        }
        self.results.append(result)
        
        status_icon = {"✅": "PASS", "❌": "FAIL", "⚠️": "WARN"}
        print(f"[{status_icon.get(status, status)}] {category} - {test_name}: {message}")
    
    def verify_project_structure(self):
        """验证项目结构完整性"""
        print("\n🏗️ 验证项目结构...")
        
        required_files = {
            "README.md": "项目说明文档",
            "docker-compose.yml": "Docker编排文件",
            "backend/main.py": "后端入口文件",
            "backend/requirements.txt": "Python依赖文件",
            "backend/app/__init__.py": "后端应用包",
            "backend/app/core/config.py": "核心配置模块",
            "backend/app/core/elasticsearch_client.py": "ES客户端",
            "backend/app/indexer/markdown_parser.py": "Markdown解析器",
            "backend/app/indexer/embeddings.py": "向量嵌入模块",
            "backend/app/indexer/indexer.py": "索引器核心",
            "backend/app/retriever/hybrid_retriever.py": "混合检索器",
            "backend/app/agent/brain_agent.py": "智能Agent",
            "backend/app/llm/providers.py": "LLM提供者",
            "backend/app/api/routes.py": "API路由",
            "plugin/manifest.json": "插件清单",
            "plugin/package.json": "插件依赖配置",
            "plugin/src/main.ts": "插件入口",
            "plugin/src/types/Settings.ts": "类型定义",
            "plugin/src/services/BrainAPI.ts": "API客户端",
            "plugin/src/views/BrainChatView.tsx": "聊天视图",
            "plugin/src/components/ChatInterface.tsx": "聊天组件",
            "examples/api_examples.py": "API使用示例",
            "docs/quick_start.md": "快速开始指南",
            "docs/architecture.md": "架构文档"
        }
        
        for file_path, description in required_files.items():
            full_path = self.project_root / file_path
            if full_path.exists():
                self.log_result("结构", f"{file_path}", "✅", f"{description} 存在")
            else:
                self.log_result("结构", f"{file_path}", "❌", f"{description} 缺失")
    
    def verify_backend_dependencies(self):
        """验证后端依赖"""
        print("\n📦 验证后端依赖...")
        
        requirements_file = self.backend_path / "requirements.txt"
        if not requirements_file.exists():
            self.log_result("依赖", "requirements.txt", "❌", "依赖文件不存在")
            return
        
        try:
            with open(requirements_file, 'r') as f:
                requirements = f.read()
                
            critical_deps = [
                "fastapi", "uvicorn", "elasticsearch", "langchain",
                "sentence-transformers", "ollama", "pydantic", "aiofiles"
            ]
            
            for dep in critical_deps:
                if dep in requirements:
                    self.log_result("依赖", f"{dep}", "✅", "依赖已声明")
                else:
                    self.log_result("依赖", f"{dep}", "⚠️", "关键依赖可能缺失")
                    
        except Exception as e:
            self.log_result("依赖", "解析requirements.txt", "❌", f"解析失败: {e}")
    
    def verify_plugin_dependencies(self):
        """验证插件依赖"""
        print("\n🔌 验证插件依赖...")
        
        package_json = self.plugin_path / "package.json"
        if not package_json.exists():
            self.log_result("插件", "package.json", "❌", "插件配置文件不存在")
            return
        
        try:
            with open(package_json, 'r') as f:
                package_data = json.load(f)
            
            dependencies = package_data.get("dependencies", {})
            dev_dependencies = package_data.get("devDependencies", {})
            all_deps = {**dependencies, **dev_dependencies}
            
            critical_deps = ["react", "react-dom", "axios", "obsidian", "typescript"]
            
            for dep in critical_deps:
                if dep in all_deps:
                    self.log_result("插件", f"{dep}", "✅", f"版本: {all_deps[dep]}")
                else:
                    self.log_result("插件", f"{dep}", "⚠️", "关键依赖可能缺失")
                    
        except Exception as e:
            self.log_result("插件", "解析package.json", "❌", f"解析失败: {e}")
    
    def verify_configuration_files(self):
        """验证配置文件"""
        print("\n⚙️ 验证配置文件...")
        
        # 检查环境配置示例
        env_example = self.backend_path / "config.env.example"
        if env_example.exists():
            self.log_result("配置", "环境配置示例", "✅", "config.env.example 存在")
            
            try:
                with open(env_example, 'r') as f:
                    content = f.read()
                    
                required_vars = [
                    "ELASTICSEARCH_URL", "DEFAULT_LLM_PROVIDER", 
                    "OLLAMA_URL", "EMBEDDING_DIMENSION"
                ]
                
                for var in required_vars:
                    if var in content:
                        self.log_result("配置", f"环境变量 {var}", "✅", "已配置")
                    else:
                        self.log_result("配置", f"环境变量 {var}", "⚠️", "可能缺失")
                        
            except Exception as e:
                self.log_result("配置", "读取环境配置", "❌", f"读取失败: {e}")
        else:
            self.log_result("配置", "环境配置示例", "❌", "config.env.example 不存在")
        
        # 检查Docker配置
        docker_compose = self.project_root / "docker-compose.yml"
        if docker_compose.exists():
            self.log_result("配置", "Docker编排", "✅", "docker-compose.yml 存在")
        else:
            self.log_result("配置", "Docker编排", "❌", "docker-compose.yml 不存在")
    
    def verify_code_syntax(self):
        """验证代码语法"""
        print("\n🔍 验证代码语法...")
        
        # 验证Python文件语法
        python_files = list(self.backend_path.rglob("*.py"))
        python_errors = 0
        
        for py_file in python_files:
            try:
                with open(py_file, 'r', encoding='utf-8') as f:
                    content = f.read()
                compile(content, py_file, 'exec')
                
            except SyntaxError as e:
                self.log_result("语法", f"Python {py_file.name}", "❌", f"语法错误: {e}")
                python_errors += 1
            except Exception as e:
                self.log_result("语法", f"Python {py_file.name}", "⚠️", f"检查失败: {e}")
        
        if python_errors == 0:
            self.log_result("语法", "Python文件", "✅", f"检查了 {len(python_files)} 个文件")
        
        # 验证TypeScript文件（基础检查）
        ts_files = list(self.plugin_path.rglob("*.ts")) + list(self.plugin_path.rglob("*.tsx"))
        
        if ts_files:
            self.log_result("语法", "TypeScript文件", "⚠️", f"找到 {len(ts_files)} 个TS文件，需要tsc编译检查")
        else:
            self.log_result("语法", "TypeScript文件", "❌", "未找到TS文件")
    
    async def verify_api_endpoints(self):
        """验证API端点可用性（如果服务运行中）"""
        print("\n🌐 验证API端点...")
        
        backend_url = "http://localhost:8000"
        
        endpoints = [
            ("/", "根路径"),
            ("/health", "健康检查"),
            ("/api/v1/health", "API健康检查"),
        ]
        
        async with aiohttp.ClientSession() as session:
            for endpoint, description in endpoints:
                try:
                    async with session.get(f"{backend_url}{endpoint}", timeout=5) as resp:
                        if resp.status == 200:
                            self.log_result("API", f"{endpoint}", "✅", f"{description} 可访问")
                        else:
                            self.log_result("API", f"{endpoint}", "⚠️", f"{description} 状态码: {resp.status}")
                            
                except aiohttp.ClientError:
                    self.log_result("API", f"{endpoint}", "⚠️", f"{description} 无法连接（服务可能未启动）")
                except Exception as e:
                    self.log_result("API", f"{endpoint}", "❌", f"{description} 错误: {e}")
    
    def verify_docker_setup(self):
        """验证Docker设置"""
        print("\n🐳 验证Docker设置...")
        
        # 检查Docker是否安装
        try:
            result = subprocess.run(["docker", "--version"], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                self.log_result("Docker", "Docker安装", "✅", result.stdout.strip())
            else:
                self.log_result("Docker", "Docker安装", "❌", "Docker未正确安装")
        except (subprocess.TimeoutExpired, FileNotFoundError):
            self.log_result("Docker", "Docker安装", "❌", "Docker未安装或不在PATH中")
        
        # 检查Docker Compose
        try:
            result = subprocess.run(["docker-compose", "--version"], 
                                  capture_output=True, text=True, timeout=10)
            if result.returncode == 0:
                self.log_result("Docker", "Docker Compose", "✅", result.stdout.strip())
            else:
                # 尝试新版本命令
                result = subprocess.run(["docker", "compose", "version"], 
                                      capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    self.log_result("Docker", "Docker Compose", "✅", result.stdout.strip())
                else:
                    self.log_result("Docker", "Docker Compose", "❌", "Docker Compose未安装")
        except (subprocess.TimeoutExpired, FileNotFoundError):
            self.log_result("Docker", "Docker Compose", "❌", "Docker Compose未安装")
    
    def verify_sample_data(self):
        """验证示例数据"""
        print("\n📚 验证示例数据...")
        
        vault_path = self.project_root / "examples" / "vault"
        if vault_path.exists():
            md_files = list(vault_path.glob("*.md"))
            if md_files:
                self.log_result("示例", "示例笔记", "✅", f"找到 {len(md_files)} 个示例文件")
                
                for md_file in md_files:
                    try:
                        with open(md_file, 'r', encoding='utf-8') as f:
                            content = f.read()
                            if len(content) > 100:  # 检查内容是否足够
                                self.log_result("示例", f"{md_file.name}", "✅", "内容完整")
                            else:
                                self.log_result("示例", f"{md_file.name}", "⚠️", "内容可能不完整")
                    except Exception as e:
                        self.log_result("示例", f"{md_file.name}", "❌", f"读取失败: {e}")
            else:
                self.log_result("示例", "示例笔记", "❌", "未找到示例Markdown文件")
        else:
            self.log_result("示例", "示例目录", "❌", "examples/vault 目录不存在")
    
    def generate_report(self):
        """生成验证报告"""
        print("\n" + "="*60)
        print("📋 验证报告摘要")
        print("="*60)
        
        # 统计结果
        total = len(self.results)
        passed = len([r for r in self.results if r["status"] == "✅"])
        failed = len([r for r in self.results if r["status"] == "❌"])
        warnings = len([r for r in self.results if r["status"] == "⚠️"])
        
        print(f"总计测试: {total}")
        print(f"✅ 通过: {passed} ({passed/total*100:.1f}%)")
        print(f"❌ 失败: {failed} ({failed/total*100:.1f}%)")
        print(f"⚠️ 警告: {warnings} ({warnings/total*100:.1f}%)")
        
        # 按类别分组
        categories = {}
        for result in self.results:
            cat = result["category"]
            if cat not in categories:
                categories[cat] = {"✅": 0, "❌": 0, "⚠️": 0}
            categories[cat][result["status"]] += 1
        
        print("\n📊 分类统计:")
        for category, stats in categories.items():
            total_cat = sum(stats.values())
            print(f"  {category}: {stats['✅']}/{total_cat} 通过, {stats['❌']} 失败, {stats['⚠️']} 警告")
        
        # 重要问题
        critical_issues = [r for r in self.results if r["status"] == "❌"]
        if critical_issues:
            print("\n🚨 需要修复的关键问题:")
            for issue in critical_issues:
                print(f"  • [{issue['category']}] {issue['test']}: {issue['message']}")
        
        # 建议
        print("\n💡 下一步建议:")
        if failed == 0:
            print("  🎉 系统验证通过！可以开始部署和测试。")
            print("  📝 运行 'docker-compose up -d' 启动服务")
            print("  🔍 运行 'python examples/api_examples.py' 测试API")
        else:
            print("  🔧 请先修复上述关键问题")
            print("  📖 查看 docs/quick_start.md 获取详细指导")
            print("  🆘 如需帮助，请查看故障排除部分")
        
        # 保存详细报告
        report_file = self.project_root / "verification_report.json"
        try:
            with open(report_file, 'w', encoding='utf-8') as f:
                json.dump(self.results, f, ensure_ascii=False, indent=2)
            print(f"\n📄 详细报告已保存到: {report_file}")
        except Exception as e:
            print(f"\n⚠️ 保存报告失败: {e}")
        
        return failed == 0
    
    async def run_verification(self):
        """运行完整验证"""
        print("🧠 私人大脑系统验证工具")
        print("="*60)
        
        # 执行各项验证
        self.verify_project_structure()
        self.verify_backend_dependencies()
        self.verify_plugin_dependencies()
        self.verify_configuration_files()
        self.verify_code_syntax()
        self.verify_docker_setup()
        self.verify_sample_data()
        await self.verify_api_endpoints()
        
        # 生成报告
        success = self.generate_report()
        
        return success

async def main():
    """主函数"""
    verifier = SystemVerifier()
    success = await verifier.run_verification()
    
    # 退出码
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    asyncio.run(main())
 