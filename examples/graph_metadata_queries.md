# Graph Metadata 查询示例

本文档展示如何在私人大脑系统中使用 Graph Metadata 进行高级查询。

## 🎯 基础概念

### Graph Metadata 结构

```json
{
  "source_id": "doc_12345",
  "target_id": "doc_67890", 
  "relation_type": "link",
  "weight": 1.0,
  "context": "Referenced in section about AI",
  "created_at": "2024-01-01T12:00:00Z"
}
```

### 关系类型

- **link**: 双链引用 `[[note]]`
- **tag**: 标签关系 `#tag`
- **folder**: 文件夹层级关系
- **embed**: 嵌入关系 `![[file]]`

## 📝 Elasticsearch 查询示例

### 1. 查找文档的所有关系

```json
{
  "query": {
    "bool": {
      "should": [
        {"term": {"source_id": "doc_12345"}},
        {"term": {"target_id": "doc_12345"}}
      ]
    }
  },
  "size": 100
}
```

### 2. 按关系类型筛选

```json
{
  "query": {
    "bool": {
      "must": [
        {"term": {"source_id": "doc_12345"}},
        {"term": {"relation_type": "link"}}
      ]
    }
  }
}
```

### 3. 查找高权重关系

```json
{
  "query": {
    "bool": {
      "must": [
        {"term": {"source_id": "doc_12345"}}
      ],
      "filter": [
        {"range": {"weight": {"gte": 0.8}}}
      ]
    }
  },
  "sort": [
    {"weight": {"order": "desc"}}
  ]
}
```

### 4. 多跳图谱查询

```json
{
  "query": {
    "bool": {
      "should": [
        {
          "bool": {
            "must": [
              {"term": {"source_id": "doc_12345"}},
              {"term": {"relation_type": "link"}}
            ]
          }
        },
        {
          "bool": {
            "must": [
              {"terms": {"source_id": ["doc_67890", "doc_11111"]}},
              {"term": {"relation_type": "link"}}
            ]
          }
        }
      ]
    }
  }
}
```

## 🐍 Python API 示例

### 基础图谱查询

```python
async def get_document_relations(es_client, doc_id):
    """获取文档的所有关系"""
    query = {
        "query": {
            "bool": {
                "should": [
                    {"term": {"source_id": doc_id}},
                    {"term": {"target_id": doc_id}}
                ]
            }
        },
        "size": 100
    }
    
    result = await es_client.search(
        index="brain_graph", 
        body=query
    )
    
    return result["hits"]["hits"]
```

### 图谱遍历查询

```python
async def find_related_documents(es_client, doc_id, max_depth=2):
    """多跳查找相关文档"""
    visited = set()
    queue = [(doc_id, 0)]
    results = []
    
    while queue:
        current_id, depth = queue.pop(0)
        
        if current_id in visited or depth >= max_depth:
            continue
            
        visited.add(current_id)
        
        # 查找直接关系
        relations = await get_document_relations(es_client, current_id)
        
        for relation in relations:
            source = relation["_source"]
            related_id = (source["target_id"] 
                         if source["source_id"] == current_id 
                         else source["source_id"])
            
            if related_id not in visited:
                results.append({
                    "doc_id": related_id,
                    "relation_type": source["relation_type"],
                    "weight": source["weight"],
                    "depth": depth + 1
                })
                queue.append((related_id, depth + 1))
    
    return results
```

### 图谱统计分析

```python
async def analyze_graph_structure(es_client):
    """分析图谱结构"""
    
    # 关系类型分布
    type_agg = {
        "aggs": {
            "relation_types": {
                "terms": {
                    "field": "relation_type",
                    "size": 10
                }
            }
        }
    }
    
    # 权重分布
    weight_agg = {
        "aggs": {
            "weight_stats": {
                "stats": {
                    "field": "weight"
                }
            },
            "weight_histogram": {
                "histogram": {
                    "field": "weight",
                    "interval": 0.1
                }
            }
        }
    }
    
    # 度数分布（节点连接数）
    degree_agg = {
        "aggs": {
            "source_degree": {
                "terms": {
                    "field": "source_id",
                    "size": 1000
                }
            },
            "target_degree": {
                "terms": {
                    "field": "target_id", 
                    "size": 1000
                }
            }
        }
    }
    
    results = {}
    
    for name, agg in [("types", type_agg), ("weights", weight_agg), ("degrees", degree_agg)]:
        result = await es_client.search(
            index="brain_graph",
            body=agg,
            size=0
        )
        results[name] = result["aggregations"]
    
    return results
```

## 🔍 混合搜索中的图谱权重

### 图谱得分计算

```python
def calculate_graph_score(doc_id, query_entities, graph_relations):
    """计算图谱相关性得分"""
    score = 0.0
    
    # 基础关系得分
    for relation in graph_relations:
        rel_type = relation["relation_type"]
        weight = relation["weight"]
        
        # 关系类型权重
        type_weights = {
            "link": 1.0,      # 双链最重要
            "tag": 0.8,       # 标签次之
            "folder": 0.3,    # 文件夹关系最轻
            "embed": 0.9      # 嵌入关系较重要
        }
        
        score += weight * type_weights.get(rel_type, 0.5)
    
    # 实体匹配加分
    for entity in query_entities:
        for relation in graph_relations:
            if entity.lower() in relation.get("context", "").lower():
                score += 2.0
    
    # 归一化
    return min(score / 10.0, 1.0)
```

### 图谱增强的混合搜索

```python
async def graph_enhanced_search(es_client, query, size=10):
    """图谱增强的混合搜索"""
    
    # 1. 基础搜索
    base_results = await hybrid_search(es_client, query, size * 2)
    
    # 2. 获取每个结果的图谱信息
    enhanced_results = []
    
    for result in base_results:
        doc_id = result["doc_id"]
        
        # 获取图谱关系
        graph_relations = await get_document_relations(es_client, doc_id)
        
        # 计算图谱得分
        query_entities = extract_entities(query)
        graph_score = calculate_graph_score(doc_id, query_entities, graph_relations)
        
        # 调整最终得分
        original_score = result["final_score"]
        boosted_score = original_score + (graph_score * 0.3)
        
        enhanced_results.append({
            **result,
            "final_score": boosted_score,
            "graph_score": graph_score,
            "graph_relations": graph_relations
        })
    
    # 3. 重新排序
    enhanced_results.sort(key=lambda x: x["final_score"], reverse=True)
    
    return enhanced_results[:size]
```

## 📊 图谱可视化查询

### D3.js 数据格式

```python
async def get_graph_visualization_data(es_client, center_doc_id, depth=2):
    """获取图谱可视化数据"""
    
    # 收集节点和边
    nodes = {}
    edges = []
    
    # BFS遍历
    visited = set()
    queue = [(center_doc_id, 0)]
    
    while queue:
        doc_id, current_depth = queue.pop(0)
        
        if doc_id in visited or current_depth > depth:
            continue
            
        visited.add(doc_id)
        
        # 获取文档信息
        doc_info = await get_document_info(es_client, doc_id)
        nodes[doc_id] = {
            "id": doc_id,
            "title": doc_info["title"],
            "type": "document",
            "depth": current_depth,
            "size": len(doc_info.get("content", "")),
            "tags": doc_info.get("tags", [])
        }
        
        # 获取关系
        relations = await get_document_relations(es_client, doc_id)
        
        for relation in relations:
            source = relation["_source"]
            related_id = (source["target_id"] 
                         if source["source_id"] == doc_id 
                         else source["source_id"])
            
            if related_id not in visited and current_depth < depth:
                queue.append((related_id, current_depth + 1))
            
            # 添加边
            edges.append({
                "source": source["source_id"],
                "target": source["target_id"],
                "type": source["relation_type"],
                "weight": source["weight"],
                "context": source.get("context", "")
            })
    
    return {
        "nodes": list(nodes.values()),
        "edges": edges
    }
```

### 图谱指标计算

```python
async def calculate_graph_metrics(es_client):
    """计算图谱网络指标"""
    
    # 获取所有关系
    all_relations = await es_client.search(
        index="brain_graph",
        body={"query": {"match_all": {}}, "size": 10000}
    )
    
    # 构建邻接表
    graph = {}
    for hit in all_relations["hits"]["hits"]:
        relation = hit["_source"]
        source = relation["source_id"]
        target = relation["target_id"]
        
        if source not in graph:
            graph[source] = []
        if target not in graph:
            graph[target] = []
            
        graph[source].append(target)
        graph[target].append(source)
    
    # 计算指标
    metrics = {
        "total_nodes": len(graph),
        "total_edges": len(all_relations["hits"]["hits"]),
        "avg_degree": sum(len(neighbors) for neighbors in graph.values()) / len(graph),
        "density": (len(all_relations["hits"]["hits"]) * 2) / (len(graph) * (len(graph) - 1)),
        "hub_nodes": []
    }
    
    # 找出hub节点（度数最高的节点）
    degree_list = [(node, len(neighbors)) for node, neighbors in graph.items()]
    degree_list.sort(key=lambda x: x[1], reverse=True)
    
    metrics["hub_nodes"] = degree_list[:10]
    
    return metrics
```

## 🎨 前端集成示例

### React组件中使用图谱数据

```typescript
interface GraphData {
  nodes: Array<{
    id: string;
    title: string;
    type: string;
    depth: number;
  }>;
  edges: Array<{
    source: string;
    target: string;
    type: string;
    weight: number;
  }>;
}

const GraphVisualization: React.FC<{docId: string}> = ({ docId }) => {
  const [graphData, setGraphData] = useState<GraphData | null>(null);
  
  useEffect(() => {
    async function loadGraph() {
      try {
        const data = await api.getDocumentGraph(docId);
        setGraphData(data);
      } catch (error) {
        console.error('加载图谱失败:', error);
      }
    }
    
    loadGraph();
  }, [docId]);
  
  return (
    <div className="graph-visualization">
      {graphData && (
        <D3ForceGraph
          nodes={graphData.nodes}
          edges={graphData.edges}
          onNodeClick={(node) => openDocument(node.id)}
        />
      )}
    </div>
  );
};
```

## 🚀 性能优化建议

### 1. 索引优化

```json
{
  "mappings": {
    "properties": {
      "source_id": {"type": "keyword"},
      "target_id": {"type": "keyword"},
      "relation_type": {"type": "keyword"},
      "weight": {"type": "float"},
      "context": {"type": "text", "analyzer": "standard"}
    }
  },
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0,
    "refresh_interval": "30s"
  }
}
```

### 2. 查询缓存

```python
from functools import lru_cache
import redis

redis_client = redis.Redis(host='localhost', port=6379, db=0)

@lru_cache(maxsize=1000)
async def cached_graph_query(doc_id: str):
    """缓存图谱查询结果"""
    cache_key = f"graph:{doc_id}"
    
    # 尝试从缓存获取
    cached = redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    
    # 执行查询
    result = await get_document_relations(es_client, doc_id)
    
    # 存入缓存（1小时过期）
    redis_client.setex(cache_key, 3600, json.dumps(result))
    
    return result
```

### 3. 批量查询

```python
async def batch_graph_query(es_client, doc_ids: List[str]):
    """批量查询多个文档的图谱关系"""
    
    query = {
        "query": {
            "bool": {
                "should": [
                    {"terms": {"source_id": doc_ids}},
                    {"terms": {"target_id": doc_ids}}
                ]
            }
        },
        "size": 10000
    }
    
    result = await es_client.search(index="brain_graph", body=query)
    
    # 按文档ID分组
    relations_by_doc = {}
    for hit in result["hits"]["hits"]:
        relation = hit["_source"]
        source_id = relation["source_id"]
        target_id = relation["target_id"]
        
        for doc_id in [source_id, target_id]:
            if doc_id in doc_ids:
                if doc_id not in relations_by_doc:
                    relations_by_doc[doc_id] = []
                relations_by_doc[doc_id].append(relation)
    
    return relations_by_doc
```

通过这些Graph Metadata查询示例，您可以充分利用知识图谱的强大功能，实现更智能的文档发现和关系分析。
 