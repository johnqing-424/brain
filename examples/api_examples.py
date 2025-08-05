"""
私人大脑系统 API 使用示例
"""

import asyncio
import aiohttp
import json
from pathlib import Path

class BrainAPIClient:
    """Brain API 客户端示例"""
    
    def __init__(self, base_url: str = "http://localhost:8000/api/v1"):
        self.base_url = base_url
        self.session = None
    
    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.session:
            await self.session.close()
    
    async def health_check(self):
        """健康检查"""
        async with self.session.get(f"{self.base_url}/health") as resp:
            return await resp.json()
    
    async def index_vault(self, vault_path: str, force_reindex: bool = False):
        """索引Vault"""
        data = {
            "vault_path": vault_path,
            "force_reindex": force_reindex
        }
        async with self.session.post(f"{self.base_url}/index", json=data) as resp:
            return await resp.json()
    
    async def search_documents(self, query: str, **kwargs):
        """搜索文档"""
        data = {
            "query": query,
            "size": kwargs.get("size", 10),
            "filters": kwargs.get("filters"),
            "weights": kwargs.get("weights")
        }
        async with self.session.post(f"{self.base_url}/search", json=data) as resp:
            return await resp.json()
    
    async def query_brain(self, question: str, **kwargs):
        """AI查询"""
        data = {
            "question": question,
            "max_tokens": kwargs.get("max_tokens", 2000),
            "stream": kwargs.get("stream", False),
            "context": kwargs.get("context")
        }
        async with self.session.post(f"{self.base_url}/query", json=data) as resp:
            return await resp.json()
    
    async def get_document_graph(self, doc_id: str):
        """获取文档图谱"""
        async with self.session.get(f"{self.base_url}/documents/{doc_id}/graph") as resp:
            return await resp.json()
    
    async def get_statistics(self):
        """获取系统统计"""
        async with self.session.get(f"{self.base_url}/stats") as resp:
            return await resp.json()

async def main():
    """主示例函数"""
    
    print("🧠 私人大脑系统 API 示例")
    print("=" * 50)
    
    async with BrainAPIClient() as client:
        
        # 1. 健康检查
        print("\n1. 健康检查...")
        try:
            health = await client.health_check()
            print(f"✅ 系统状态: {health}")
        except Exception as e:
            print(f"❌ 连接失败: {e}")
            return
        
        # 2. 获取系统统计
        print("\n2. 获取系统统计...")
        try:
            stats = await client.get_statistics()
            print(f"📊 统计信息:")
            print(f"   - 文档总数: {stats['total_documents']}")
            print(f"   - 向量嵌入: {stats['total_embeddings']}")
            print(f"   - 图谱关系: {stats['total_relations']}")
        except Exception as e:
            print(f"❌ 获取统计失败: {e}")
        
        # 3. 索引示例（需要实际的vault路径）
        print("\n3. 索引Vault示例...")
        vault_path = "./examples/vault"  # 示例路径
        if Path(vault_path).exists():
            try:
                result = await client.index_vault(vault_path)
                print(f"✅ 索引启动: {result}")
            except Exception as e:
                print(f"❌ 索引失败: {e}")
        else:
            print(f"⚠️ Vault路径不存在: {vault_path}")
        
        # 4. 搜索示例
        print("\n4. 搜索文档示例...")
        search_queries = [
            "机器学习",
            "Python编程",
            "知识管理",
            "AI应用"
        ]
        
        for query in search_queries:
            try:
                results = await client.search_documents(
                    query=query,
                    size=5,
                    weights={
                        "bm25": 1.0,
                        "vector": 1.2,
                        "graph": 0.8,
                        "recency": 0.3
                    }
                )
                
                print(f"\n🔍 搜索 '{query}':")
                print(f"   找到 {results['total_results']} 个结果")
                
                for i, result in enumerate(results['results'][:3], 1):
                    print(f"   {i}. {result['doc']['title']} (相关性: {result['final_score']:.2f})")
                    
                    # 显示匹配原因
                    if result.get('relevance_explanation'):
                        for reason in result['relevance_explanation'][:2]:
                            print(f"      - {reason}")
                
            except Exception as e:
                print(f"❌ 搜索 '{query}' 失败: {e}")
        
        # 5. AI查询示例
        print("\n5. AI查询示例...")
        ai_questions = [
            "什么是机器学习？",
            "如何开始学习Python？",
            "知识管理的最佳实践有哪些？",
            "AI在日常工作中的应用场景"
        ]
        
        for question in ai_questions:
            try:
                response = await client.query_brain(
                    question=question,
                    max_tokens=500
                )
                
                print(f"\n🤖 问题: {question}")
                print(f"📝 回答: {response['answer'][:200]}...")
                print(f"📚 使用了 {len(response.get('sources', []))} 个知识库来源")
                print(f"🧠 推理步骤: {len(response.get('reasoning_steps', []))} 步")
                
            except Exception as e:
                print(f"❌ AI查询失败: {e}")
        
        # 6. 图谱查询示例
        print("\n6. 图谱关系示例...")
        try:
            # 首先搜索一个文档
            search_result = await client.search_documents("机器学习", size=1)
            
            if search_result['results']:
                doc_id = search_result['results'][0]['doc_id']
                doc_title = search_result['results'][0]['doc']['title']
                
                graph_data = await client.get_document_graph(doc_id)
                
                print(f"\n🔗 文档 '{doc_title}' 的图谱关系:")
                print(f"   总关系数: {graph_data['total_relations']}")
                
                # 按关系类型分组
                relations_by_type = {}
                for relation in graph_data['relations']:
                    rel_type = relation['type']
                    if rel_type not in relations_by_type:
                        relations_by_type[rel_type] = []
                    relations_by_type[rel_type].append(relation)
                
                for rel_type, rels in relations_by_type.items():
                    print(f"   {rel_type}: {len(rels)} 个关系")
                    for rel in rels[:3]:  # 显示前3个
                        print(f"      → {rel['target']} (权重: {rel['weight']})")
                        
        except Exception as e:
            print(f"❌ 图谱查询失败: {e}")

# Graph-RAG 查询示例
async def graph_rag_example():
    """Graph-RAG 查询示例"""
    
    print("\n🕸️ Graph-RAG 查询示例")
    print("=" * 50)
    
    async with BrainAPIClient() as client:
        
        # 复杂的多跳查询示例
        complex_queries = [
            {
                "question": "机器学习和深度学习的关系是什么？",
                "description": "测试概念关联查询"
            },
            {
                "question": "Python在数据科学中的具体应用有哪些？",
                "description": "测试应用场景查询"
            },
            {
                "question": "我之前写过关于神经网络的笔记吗？如果有，主要内容是什么？",
                "description": "测试个人知识库查询"
            }
        ]
        
        for query_info in complex_queries:
            question = query_info["question"]
            description = query_info["description"]
            
            print(f"\n🔍 {description}")
            print(f"❓ 问题: {question}")
            
            try:
                # 先进行搜索获取相关文档
                search_results = await client.search_documents(
                    query=question,
                    size=10,
                    weights={
                        "bm25": 1.0,    # 关键词匹配
                        "vector": 1.5,  # 语义相似性（增强）
                        "graph": 1.2,   # 图谱关系（增强）
                        "recency": 0.5  # 时间因素
                    }
                )
                
                print(f"🔍 搜索阶段: 找到 {search_results['total_results']} 个相关文档")
                
                # 使用搜索结果作为上下文进行AI查询
                context_docs = []
                for result in search_results['results'][:5]:
                    context_docs.append({
                        "title": result['doc']['title'],
                        "content": result['doc']['content'][:500],
                        "relevance": result['final_score'],
                        "relations": result.get('graph_relations', {})
                    })
                
                ai_response = await client.query_brain(
                    question=question,
                    context={"documents": context_docs},
                    max_tokens=1000
                )
                
                print(f"🤖 AI推理阶段:")
                print(f"   回答: {ai_response['answer']}")
                print(f"   使用来源: {len(ai_response.get('sources', []))} 个")
                print(f"   推理步骤: {len(ai_response.get('reasoning_steps', []))} 步")
                print(f"   基于知识库: {'是' if ai_response.get('context_used') else '否'}")
                
                # 分析图谱关系
                if ai_response.get('sources'):
                    print(f"🕸️ 图谱分析:")
                    for source in ai_response['sources'][:3]:
                        graph_rels = source.get('graph_relations', {})
                        total_rels = sum(len(rels) for rels in graph_rels.values())
                        print(f"   '{source['doc']['title']}': {total_rels} 个关系")
                
            except Exception as e:
                print(f"❌ 查询失败: {e}")

# 混合搜索权重测试
async def hybrid_search_test():
    """混合搜索权重效果测试"""
    
    print("\n⚖️ 混合搜索权重测试")
    print("=" * 50)
    
    async with BrainAPIClient() as client:
        
        test_query = "机器学习算法"
        
        # 不同权重配置
        weight_configs = [
            {
                "name": "BM25优先",
                "weights": {"bm25": 2.0, "vector": 0.5, "graph": 0.5, "recency": 0.2}
            },
            {
                "name": "语义优先", 
                "weights": {"bm25": 0.5, "vector": 2.0, "graph": 0.5, "recency": 0.2}
            },
            {
                "name": "图谱优先",
                "weights": {"bm25": 0.5, "vector": 0.5, "graph": 2.0, "recency": 0.2}
            },
            {
                "name": "平衡配置",
                "weights": {"bm25": 1.0, "vector": 1.0, "graph": 1.0, "recency": 0.5}
            }
        ]
        
        for config in weight_configs:
            print(f"\n🎯 配置: {config['name']}")
            print(f"   权重: {config['weights']}")
            
            try:
                results = await client.search_documents(
                    query=test_query,
                    size=5,
                    weights=config['weights']
                )
                
                print(f"   结果数: {results['total_results']}")
                
                for i, result in enumerate(results['results'][:3], 1):
                    scores = result['normalized_scores']
                    print(f"   {i}. {result['doc']['title']}")
                    print(f"      总分: {result['final_score']:.3f}")
                    print(f"      BM25: {scores['bm25']:.3f}, 向量: {scores['vector']:.3f}, 图谱: {scores['graph']:.3f}")
                
            except Exception as e:
                print(f"❌ 测试失败: {e}")

if __name__ == "__main__":
    print("🚀 启动API示例...")
    
    # 运行主示例
    asyncio.run(main())
    
    # 运行Graph-RAG示例
    asyncio.run(graph_rag_example())
    
    # 运行混合搜索测试
    asyncio.run(hybrid_search_test())
    
    print("\n✅ 示例运行完成！")
 