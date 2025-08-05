#!/usr/bin/env python3
"""
快速功能测试脚本
测试私人大脑系统的核心功能
"""

import asyncio
import aiohttp
import json
import sys
from pathlib import Path

async def test_backend_api():
    """测试后端API功能"""
    print("🔧 测试后端API功能...")
    
    base_url = "http://localhost:8000"
    
    async with aiohttp.ClientSession() as session:
        
        # 1. 健康检查
        print("\n1. 健康检查...")
        try:
            async with session.get(f"{base_url}/health") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(f"   ✅ 后端服务健康: {data}")
                else:
                    print(f"   ❌ 健康检查失败: {resp.status}")
                    return False
        except Exception as e:
            print(f"   ❌ 无法连接后端服务: {e}")
            print("   💡 请先启动后端服务: docker-compose up -d")
            return False
        
        # 2. 获取统计信息
        print("\n2. 获取系统统计...")
        try:
            async with session.get(f"{base_url}/api/v1/stats") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(f"   ✅ 文档数: {data.get('total_documents', 0)}")
                    print(f"   ✅ 向量数: {data.get('total_embeddings', 0)}")
                    print(f"   ✅ 关系数: {data.get('total_relations', 0)}")
                else:
                    print(f"   ⚠️ 获取统计失败: {resp.status}")
        except Exception as e:
            print(f"   ❌ 统计API错误: {e}")
        
        # 3. 测试搜索功能
        print("\n3. 测试搜索功能...")
        search_data = {
            "query": "机器学习",
            "size": 5
        }
        
        try:
            async with session.post(f"{base_url}/api/v1/search", json=search_data) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(f"   ✅ 搜索成功，找到 {data.get('total_results', 0)} 个结果")
                    
                    for i, result in enumerate(data.get('results', [])[:3], 1):
                        title = result.get('doc', {}).get('title', 'Unknown')
                        score = result.get('final_score', 0)
                        print(f"      {i}. {title} (相关性: {score:.2f})")
                else:
                    print(f"   ⚠️ 搜索失败: {resp.status}")
        except Exception as e:
            print(f"   ❌ 搜索API错误: {e}")
        
        # 4. 测试AI问答
        print("\n4. 测试AI问答...")
        query_data = {
            "question": "什么是机器学习？",
            "max_tokens": 500
        }
        
        try:
            async with session.post(f"{base_url}/api/v1/query", json=query_data) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    answer = data.get('answer', '')
                    sources = data.get('sources', [])
                    
                    print(f"   ✅ AI回答成功")
                    print(f"   📝 回答长度: {len(answer)} 字符")
                    print(f"   📚 引用来源: {len(sources)} 个")
                    print(f"   🧠 推理步骤: {len(data.get('reasoning_steps', []))} 步")
                    
                    if answer:
                        print(f"   💬 回答预览: {answer[:100]}...")
                else:
                    print(f"   ⚠️ AI问答失败: {resp.status}")
        except Exception as e:
            print(f"   ❌ AI问答API错误: {e}")
        
        return True

async def test_elasticsearch():
    """测试Elasticsearch连接"""
    print("\n🔍 测试Elasticsearch...")
    
    es_url = "http://localhost:9200"
    
    async with aiohttp.ClientSession() as session:
        
        # 集群健康检查
        try:
            async with session.get(f"{es_url}/_cluster/health") as resp:
                if resp.status == 200:
                    data = await resp.json()
                    status = data.get('status', 'unknown')
                    print(f"   ✅ ES集群状态: {status}")
                    print(f"   📊 节点数: {data.get('number_of_nodes', 0)}")
                else:
                    print(f"   ❌ ES健康检查失败: {resp.status}")
                    return False
        except Exception as e:
            print(f"   ❌ 无法连接Elasticsearch: {e}")
            print("   💡 请检查ES服务: docker-compose ps elasticsearch")
            return False
        
        # 检查索引
        try:
            async with session.get(f"{es_url}/_cat/indices?v&format=json") as resp:
                if resp.status == 200:
                    indices = await resp.json()
                    brain_indices = [idx for idx in indices if idx.get('index', '').startswith('brain')]
                    
                    print(f"   📋 找到 {len(brain_indices)} 个大脑系统索引:")
                    for idx in brain_indices:
                        name = idx.get('index', '')
                        docs = idx.get('docs.count', '0')
                        size = idx.get('store.size', '0b')
                        print(f"      • {name}: {docs} 文档, {size}")
                else:
                    print(f"   ⚠️ 获取索引信息失败: {resp.status}")
        except Exception as e:
            print(f"   ❌ 索引查询错误: {e}")
        
        return True

def test_file_structure():
    """测试文件结构"""
    print("📁 检查关键文件结构...")
    
    current_dir = Path(__file__).parent
    
    critical_files = [
        "README.md",
        "docker-compose.yml", 
        "backend/main.py",
        "backend/requirements.txt",
        "plugin/manifest.json",
        "plugin/package.json"
    ]
    
    missing_files = []
    
    for file_path in critical_files:
        full_path = current_dir / file_path
        if full_path.exists():
            print(f"   ✅ {file_path}")
        else:
            print(f"   ❌ {file_path} (缺失)")
            missing_files.append(file_path)
    
    if missing_files:
        print(f"\n   ⚠️ 发现 {len(missing_files)} 个关键文件缺失")
        return False
    
    print("   ✅ 所有关键文件都存在")
    return True

async def test_sample_indexing():
    """测试示例数据索引"""
    print("\n📚 测试示例数据索引...")
    
    base_url = "http://localhost:8000"
    
    # 检查示例vault目录
    vault_path = Path(__file__).parent / "examples" / "vault"
    if not vault_path.exists():
        print("   ⚠️ 示例vault目录不存在，跳过索引测试")
        return True
    
    md_files = list(vault_path.glob("*.md"))
    if not md_files:
        print("   ⚠️ 未找到示例Markdown文件，跳过索引测试")
        return True
    
    print(f"   📝 找到 {len(md_files)} 个示例文件")
    
    # 尝试索引示例数据
    async with aiohttp.ClientSession() as session:
        index_data = {
            "vault_path": str(vault_path.absolute()),
            "force_reindex": True
        }
        
        try:
            async with session.post(f"{base_url}/api/v1/index", json=index_data) as resp:
                if resp.status == 200:
                    data = await resp.json()
                    print(f"   ✅ 索引任务启动成功: {data.get('message', '')}")
                    
                    # 等待一段时间让索引完成
                    print("   ⏳ 等待索引完成...")
                    await asyncio.sleep(5)
                    
                    # 检查索引结果
                    async with session.get(f"{base_url}/api/v1/stats") as stats_resp:
                        if stats_resp.status == 200:
                            stats = await stats_resp.json()
                            docs = stats.get('total_documents', 0)
                            if docs > 0:
                                print(f"   ✅ 索引完成，共 {docs} 个文档")
                            else:
                                print("   ⚠️ 索引可能仍在进行中")
                        
                else:
                    print(f"   ⚠️ 索引请求失败: {resp.status}")
                    return False
                    
        except Exception as e:
            print(f"   ❌ 索引测试错误: {e}")
            return False
    
    return True

async def main():
    """主测试函数"""
    print("🧠 私人大脑系统快速功能测试")
    print("="*50)
    
    all_passed = True
    
    # 1. 文件结构检查
    if not test_file_structure():
        all_passed = False
    
    # 2. ES连接测试
    if not await test_elasticsearch():
        all_passed = False
    
    # 3. 后端API测试
    if not await test_backend_api():
        all_passed = False
    
    # 4. 示例数据索引测试
    if not await test_sample_indexing():
        all_passed = False
    
    # 总结
    print("\n" + "="*50)
    if all_passed:
        print("🎉 所有测试通过！系统运行正常。")
        print("\n💡 下一步建议:")
        print("   1. 在Obsidian中安装插件")
        print("   2. 配置插件连接到 http://localhost:8000")
        print("   3. 开始使用AI助手功能")
        print("   4. 索引您的真实笔记")
    else:
        print("❌ 部分测试失败，请检查系统配置。")
        print("\n🔧 故障排除:")
        print("   1. 确保Docker服务正在运行")
        print("   2. 检查docker-compose.yml配置")
        print("   3. 查看服务日志: docker-compose logs")
        print("   4. 重启服务: docker-compose restart")
    
    return all_passed

if __name__ == "__main__":
    success = asyncio.run(main())
    sys.exit(0 if success else 1)
 