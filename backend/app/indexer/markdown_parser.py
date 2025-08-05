"""
Markdown解析器 - 支持Obsidian语法（双链、标签、元数据）
"""

import re
import hashlib
from typing import Dict, List, Set, Tuple, Optional
from pathlib import Path
from datetime import datetime

import frontmatter
import markdown
from markdown.extensions import toc

class ObsidianMarkdownParser:
    """Obsidian Markdown解析器"""
    
    def __init__(self):
        self.md_processor = markdown.Markdown(
            extensions=['toc', 'tables', 'fenced_code', 'codehilite'],
            extension_configs={
                'toc': {'anchorlink': True}
            }
        )
    
    def parse_file(self, file_path: Path) -> Dict:
        """解析单个Markdown文件"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                post = frontmatter.load(f)
            
            content = post.content
            metadata = post.metadata
            
            # 提取文档信息
            doc_info = {
                'id': self._generate_doc_id(file_path),
                'title': self._extract_title(content, metadata, file_path),
                'content': content,
                'raw_content': content,
                'path': str(file_path),
                'frontmatter': metadata,
                'created_at': self._get_file_time(file_path, 'created'),
                'updated_at': self._get_file_time(file_path, 'modified'),
                'file_hash': self._calculate_hash(content),
                'word_count': len(content.split())
            }
            
            # 提取Obsidian特性
            doc_info.update(self._extract_obsidian_features(content))
            
            # 解析层级结构
            doc_info['hierarchy'] = self._extract_hierarchy(file_path)
            doc_info['folder_path'] = str(file_path.parent)
            
            return doc_info
            
        except Exception as e:
            raise Exception(f"解析文件失败 {file_path}: {e}")
    
    def _generate_doc_id(self, file_path: Path) -> str:
        """生成文档唯一ID"""
        return hashlib.md5(str(file_path).encode()).hexdigest()
    
    def _extract_title(self, content: str, metadata: Dict, file_path: Path) -> str:
        """提取文档标题"""
        # 优先级：frontmatter > 第一个H1 > 文件名
        if metadata.get('title'):
            return metadata['title']
        
        # 查找第一个H1标题
        h1_match = re.search(r'^#\s+(.+)$', content, re.MULTILINE)
        if h1_match:
            return h1_match.group(1).strip()
        
        # 使用文件名
        return file_path.stem
    
    def _extract_obsidian_features(self, content: str) -> Dict:
        """提取Obsidian特性：双链、标签、嵌入等"""
        features = {
            'links': [],
            'wikilinks': [],  # 详细的双链信息
            'backlinks': [],
            'tags': [],
            'embeds': [],
            'aliases': []
        }
        
        # 提取双链 [[Link]] 或 [[Link|Alias]]
        link_pattern = r'\[\[([^\]]+)\]\]'
        link_matches = re.finditer(link_pattern, content)
        
        for match in link_matches:
            link_text = match.group(1)
            start_pos = match.start()
            end_pos = match.end()
            
            if '|' in link_text:
                target, alias = link_text.split('|', 1)
                target = target.strip()
                alias = alias.strip()
                features['aliases'].append(alias)
            else:
                target = link_text.strip()
                alias = target
            
            # 简单的链接列表
            features['links'].append(target)
            
            # 详细的wikilink信息
            features['wikilinks'].append({
                'target': target,
                'text': alias,
                'start_pos': start_pos,
                'end_pos': end_pos,
                'context': self._extract_link_context(content, start_pos, end_pos)
            })
        
        # 提取标签 #tag 或 #tag/subtag
        tag_pattern = r'#([a-zA-Z0-9_\-/\u4e00-\u9fff]+)'
        tags = re.findall(tag_pattern, content)
        features['tags'] = list(set(tags))  # 去重
        
        # 提取嵌入 ![[File]]
        embed_pattern = r'!\[\[([^\]]+)\]\]'
        embeds = re.findall(embed_pattern, content)
        features['embeds'] = embeds
        
        # 提取行内代码和代码块中的特殊引用
        self._extract_code_references(content, features)
        
        return features
    
    def _extract_link_context(self, content: str, start_pos: int, end_pos: int, context_length: int = 50) -> str:
        """提取链接周围的上下文"""
        try:
            # 获取链接前后的文本
            context_start = max(0, start_pos - context_length)
            context_end = min(len(content), end_pos + context_length)
            
            context = content[context_start:context_end]
            # 清理换行符和多余空格
            context = ' '.join(context.split())
            
            return context
        except Exception:
            return ""
    
    def _extract_code_references(self, content: str, features: Dict):
        """提取代码中的引用"""
        # 提取行内代码
        inline_code = re.findall(r'`([^`]+)`', content)
        
        # 提取代码块
        code_blocks = re.findall(r'```[\s\S]*?```', content)
        
        # 这里可以扩展提取代码中的特殊引用
        # 比如函数调用、API引用等
        pass
    
    def _extract_hierarchy(self, file_path: Path) -> List[str]:
        """提取文件层级结构"""
        parts = file_path.parts
        # 返回从根目录开始的层级
        return list(parts[:-1])  # 排除文件名
    
    def _get_file_time(self, file_path: Path, time_type: str) -> str:
        """获取文件时间"""
        try:
            stat = file_path.stat()
            if time_type == 'created':
                timestamp = stat.st_ctime
            else:  # modified
                timestamp = stat.st_mtime
            
            return datetime.fromtimestamp(timestamp).isoformat()
        except:
            return datetime.now().isoformat()
    
    def _calculate_hash(self, content: str) -> str:
        """计算内容哈希"""
        return hashlib.sha256(content.encode()).hexdigest()
    
    def extract_chunks(self, content: str, chunk_size: int = 512, overlap: int = 50) -> List[Dict]:
        """将内容分块处理"""
        chunks = []
        
        # 按段落分割
        paragraphs = content.split('\n\n')
        
        current_chunk = ""
        chunk_id = 0
        
        for para in paragraphs:
            # 如果当前块加上新段落超过大小限制
            if len(current_chunk) + len(para) > chunk_size and current_chunk:
                # 保存当前块
                chunks.append({
                    'chunk_id': chunk_id,
                    'text': current_chunk.strip(),
                    'start_pos': len(''.join([c['text'] for c in chunks])),
                    'end_pos': len(''.join([c['text'] for c in chunks])) + len(current_chunk),
                    'chunk_type': 'content'
                })
                
                # 开始新块，保留重叠
                if overlap > 0:
                    overlap_text = current_chunk[-overlap:]
                    current_chunk = overlap_text + "\n\n" + para
                else:
                    current_chunk = para
                
                chunk_id += 1
            else:
                if current_chunk:
                    current_chunk += "\n\n" + para
                else:
                    current_chunk = para
        
        # 添加最后一块
        if current_chunk:
            chunks.append({
                'chunk_id': chunk_id,
                'text': current_chunk.strip(),
                'start_pos': len(''.join([c['text'] for c in chunks])),
                'end_pos': len(''.join([c['text'] for c in chunks])) + len(current_chunk),
                'chunk_type': 'content'
            })
        
        return chunks
    
    def extract_headers(self, content: str) -> List[Dict]:
        """提取标题层级结构"""
        headers = []
        lines = content.split('\n')
        
        for i, line in enumerate(lines):
            line = line.strip()
            if line.startswith('#'):
                # 计算标题级别
                level = 0
                for char in line:
                    if char == '#':
                        level += 1
                    else:
                        break
                
                title = line[level:].strip()
                if title:
                    headers.append({
                        'level': level,
                        'title': title,
                        'line_number': i + 1,
                        'anchor': self._generate_anchor(title)
                    })
        
        return headers
    
    def _generate_anchor(self, title: str) -> str:
        """生成标题锚点"""
        # 简单的锚点生成逻辑
        anchor = re.sub(r'[^\w\s\-\u4e00-\u9fff]', '', title)
        anchor = re.sub(r'\s+', '-', anchor).lower()
        return anchor
    
    def extract_graph_relations(self, doc_info: Dict) -> List[Dict]:
        """提取图谱关系"""
        relations = []
        doc_id = doc_info['id']
        
        # 链接关系
        for link in doc_info.get('links', []):
            relations.append({
                'source_id': doc_id,
                'target_id': self._normalize_link(link),
                'relation_type': 'link',
                'weight': 1.0,
                'context': f"Referenced in {doc_info['title']}",
                'created_at': datetime.now().isoformat()
            })
        
        # 标签关系
        for tag in doc_info.get('tags', []):
            relations.append({
                'source_id': doc_id,
                'target_id': f"tag:{tag}",
                'relation_type': 'tag',
                'weight': 0.8,
                'context': f"Tagged in {doc_info['title']}",
                'created_at': datetime.now().isoformat()
            })
        
        # 文件夹关系
        if doc_info.get('folder_path'):
            relations.append({
                'source_id': doc_id,
                'target_id': f"folder:{doc_info['folder_path']}",
                'relation_type': 'folder',
                'weight': 0.5,
                'context': f"Located in {doc_info['folder_path']}",
                'created_at': datetime.now().isoformat()
            })
        
        return relations
    
    def _normalize_link(self, link: str) -> str:
        """标准化链接名称"""
        # 移除文件扩展名，转换为小写等
        link = link.lower().strip()
        if link.endswith('.md'):
            link = link[:-3]
        return f"doc:{link}"

