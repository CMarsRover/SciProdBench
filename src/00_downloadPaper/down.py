import os
import time
import json
import requests
import xml.etree.ElementTree as ET
from urllib.parse import quote

# 配置参数
SAVE_DIR = "arxiv_single_cell_papers"
MAX_RESULTS = 50
# 检索策略：单细胞关键词 + 方法/工具关键词 + q-bio.QM/GN分类
SEARCH_QUERY = 'all:"single-cell" AND all:"method" AND (cat:q-bio.QM OR cat:q-bio.GN)'

def fetch_arxiv_papers():
    if not os.path.exists(SAVE_DIR):
        os.makedirs(SAVE_DIR)
        
    print(f"开始检索 arXiv，获取最新 {MAX_RESULTS} 篇单细胞相关论文...")
    
    # 构建 API 请求
    url = f'http://export.arxiv.org/api/query?search_query={quote(SEARCH_QUERY)}&sortBy=submittedDate&sortOrder=descending&max_results={MAX_RESULTS}'
    response = requests.get(url)
    
    if response.status_code != 200:
        print(f"API 请求失败，状态码: {response.status_code}")
        return

    # 解析 XML 响应
    root = ET.fromstring(response.content)
    namespace = {'atom': 'http://www.w3.org/2005/Atom'}
    
    metadata_list = []
    
    entries = root.findall('atom:entry', namespace)
    print(f"成功检索到 {len(entries)} 篇文章，开始下载 PDF...\n")

    for i, entry in enumerate(entries):
        title = entry.find('atom:title', namespace).text.replace('\n', ' ').strip()
        abstract = entry.find('atom:summary', namespace).text.replace('\n', ' ').strip()
        published = entry.find('atom:published', namespace).text
        paper_id = entry.find('atom:id', namespace).text.split('/')[-1]
        
        # 获取 PDF 链接
        pdf_url = None
        for link in entry.findall('atom:link', namespace):
            if link.attrib.get('title') == 'pdf':
                pdf_url = link.attrib.get('href')
                break
                
        if not pdf_url:
            print(f"[{i+1}/{MAX_RESULTS}] 警告: 未找到 {paper_id} 的 PDF 链接，跳过。")
            continue

        # 记录元数据
        metadata_list.append({
            "id": paper_id,
            "title": title,
            "published": published,
            "abstract": abstract,
            "pdf_url": pdf_url
        })

        # 下载 PDF
        pdf_filename = os.path.join(SAVE_DIR, f"{paper_id}.pdf")
        if os.path.exists(pdf_filename):
            print(f"[{i+1}/{MAX_RESULTS}] 已存在: {paper_id}.pdf")
            continue
            
        print(f"[{i+1}/{MAX_RESULTS}] 正在下载: {paper_id} - {title[:40]}...")
        try:
            pdf_response = requests.get(pdf_url + ".pdf", stream=True) # arXiv API 的 pdf link 通常需要加 .pdf 后缀确保下载文件格式
            with open(pdf_filename, 'wb') as f:
                for chunk in pdf_response.iter_content(chunk_size=8192):
                    f.write(chunk)
            # 遵守 arXiv 爬虫规范，适度休眠防止被封 IP
            time.sleep(3) 
        except Exception as e:
            print(f"下载失败 {paper_id}: {e}")

    # 保存元数据为 JSON，方便后续 Pipeline 读取
    metadata_path = os.path.join(SAVE_DIR, "metadata.json")
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(metadata_list, f, ensure_ascii=False, indent=4)
        
    print(f"\n✅ 全部完成！PDF 和 metadata.json 已保存在 '{SAVE_DIR}' 目录下。")

if __name__ == "__main__":
    fetch_arxiv_papers()