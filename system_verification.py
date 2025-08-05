#!/usr/bin/env python3
"""
私人大脑系统 - 系统验证脚本
"""

import requests
import json
import sys
from typing import Dict, Any

def test_api_endpoint(url: str, method: str = "GET", data: Any = None) -> Dict[str, Any]:
    """测试API端点"""
    try:
        if method == "GET":
            response = requests.get(url, timeout=10)
        elif method == "POST":
            response = requests.post(url, json=data, timeout=10)
        
        if response.status_code == 200:
            return {
                "status": "✅ 成功",
                "data": response.json() if response.content else None,
                "status_code": response.status_code
            }
        else:
            return {
                "status": "❌ 失败",
                "error": f"HTTP {response.status_code}",
                "status_code": response.status_code
            }
    except requests.exceptions.RequestException as e:
        return {
            "status": "❌ 连接失败",
            "error": str(e),
            "status_code": None
        }

def main():
    """主验证流程"""
    print("🧠 私人大脑系统 - 系统验证")
    print("=" * 50)
    
    # 测试配置
    tests = [
        {
            "name": "FastAPI 根路径",
            "url": "http://localhost:8000/",
            "method": "GET"
        },
        {
            "name": "API 健康检查",
            "url": "http://localhost:8000/health",
            "method": "GET"
        },
        {
            "name": "API v1 健康检查",
            "url": "http://localhost:8000/api/v1/health",
            "method": "GET"
        },
        {
            "name": "系统统计信息",
            "url": "http://localhost:8000/api/v1/stats",
            "method": "GET"
        },
        {
            "name": "搜索功能（占位符）",
            "url": "http://localhost:8000/api/v1/search",
            "method": "POST",
            "data": {}
        },
        {
            "name": "查询功能（占位符）",
            "url": "http://localhost:8000/api/v1/query",
            "method": "POST",
            "data": {}
        },
        {
            "name": "索引功能（占位符）",
            "url": "http://localhost:8000/api/v1/index",
            "method": "POST",
            "data": {}
        },
        {
            "name": "Elasticsearch 集群健康",
            "url": "http://localhost:9200/_cluster/health",
            "method": "GET"
        },
        {
            "name": "Elasticsearch 节点信息",
            "url": "http://localhost:9200/_nodes",
            "method": "GET"
        },
        {
            "name": "Ollama 服务",
            "url": "http://localhost:11434/api/tags",
            "method": "GET"
        }
    ]
    
    # 执行测试
    results = []
    for test in tests:
        print(f"\n🔍 测试: {test['name']}")
        print(f"   URL: {test['url']}")
        
        result = test_api_endpoint(
            test['url'], 
            test.get('method', 'GET'), 
            test.get('data')
        )
        
        print(f"   结果: {result['status']}")
        
        if result.get('data'):
            # 显示关键信息
            data = result['data']
            if 'status' in data:
                print(f"   状态: {data['status']}")
            if 'version' in data:
                print(f"   版本: {data['version']}")
            if 'message' in data:
                print(f"   消息: {data['message']}")
            if 'cluster_name' in data:
                print(f"   集群: {data['cluster_name']}")
        
        if result.get('error'):
            print(f"   错误: {result['error']}")
        
        results.append({
            "test": test['name'],
            "result": result
        })
    
    # 汇总结果
    print("\n" + "=" * 50)
    print("📊 测试结果汇总")
    print("=" * 50)
    
    success_count = 0
    total_count = len(results)
    
    for result in results:
        status_icon = "✅" if "成功" in result['result']['status'] else "❌"
        print(f"{status_icon} {result['test']}")
        if "成功" in result['result']['status']:
            success_count += 1
    
    success_rate = (success_count / total_count) * 100
    print(f"\n📈 成功率: {success_count}/{total_count} ({success_rate:.1f}%)")
    
    if success_rate >= 80:
        print("🎉 系统验证通过！私人大脑系统基础功能正常运行。")
        return 0
    else:
        print("⚠️ 系统验证未完全通过，请检查失败的服务。")
        return 1

if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)