import os
import requests
import json
import tarfile
import time
import urllib.request
import xml.etree.ElementTree as ET

# ================= 配置区 =================
# NCBI 要求 API 请求必须附带邮箱，请替换为你的真实邮箱
EMAIL = "jiadongchen666@gmail.com"
TOOL_NAME = "AI4S_Data_Pipeline"
SAVE_DIR = "pmc_single_cell_papers"
MAX_RESULTS = 50

# 针对单细胞方法学的精准检索式 (已添加 open access 过滤器)
SEARCH_QUERY = '("single-cell RNA sequencing"[Title/Abstract] OR "scRNA-seq"[Title/Abstract]) AND ("method"[Title/Abstract] OR "pipeline"[Title/Abstract] OR "tool"[Title/Abstract]) AND "open access"[filter]'
# ==========================================


def fetch_pmc_oa_papers():
    if not os.path.exists(SAVE_DIR):
        os.makedirs(SAVE_DIR)

    print(f"1. 开始在 PMC 中检索，目标 {MAX_RESULTS} 篇...")

    # 步骤 1: 使用 esearch 获取 PMCID 列表
    esearch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
    search_params = {
        "db": "pmc",
        "term": SEARCH_QUERY,
        "retmax": MAX_RESULTS,
        "retmode": "json",
        "tool": TOOL_NAME,
        "email": EMAIL
    }

    search_resp = requests.get(esearch_url, params=search_params)
    if search_resp.status_code != 200:
        print(f"esearch 请求失败: {search_resp.status_code}")
        return

    pmcids = search_resp.json().get("esearchresult", {}).get("idlist", [])
    print(f"成功获取到 {len(pmcids)} 个 PMCID。开始逐个获取打包下载链接...\n")

    metadata_list = []

    # 步骤 2: 遍历 PMCID，使用 oa.fcgi 获取 FTP 链接并下载
    for i, pmcid in enumerate(pmcids):
        print(f"[{i+1}/{len(pmcids)}] 处理 PMC{pmcid} ...")

        oa_url = f"https://www.ncbi.nlm.nih.gov/pmc/utils/oa/oa.fcgi?id=PMC{pmcid}"
        oa_resp = requests.get(oa_url)

        if oa_resp.status_code != 200:
            print(f"  获取 PMC{pmcid} 链接失败，跳过。")
            continue

        root = ET.fromstring(oa_resp.content)

        # 寻找包含 PDF 甚至 XML 的 tgz 文件链接
        ftp_link = None
        for link in root.iter('link'):
            if link.attrib.get('format') == 'tgz':
                ftp_link = link.attrib.get('href')
                break

        if not ftp_link:
            print(f"  未找到 PMC{pmcid} 的 OA 下载包，可能无权限，跳过。")
            continue

        # 将 ftp:// 替换为 https:// 进行常规下载 (NCBI 支持 https)
        download_url = ftp_link.replace("ftp://", "https://")
        tgz_filename = os.path.join(SAVE_DIR, f"PMC{pmcid}.tar.gz")
        extract_folder = os.path.join(SAVE_DIR, f"PMC{pmcid}_files")

        try:
            # 下载 tgz 文件
            urllib.request.urlretrieve(download_url, tgz_filename)

            # 解压提取 PDF 和 XML
            os.makedirs(extract_folder, exist_ok=True)
            with tarfile.open(tgz_filename, "r:gz") as tar:
                # 只提取 PDF 和 nxml 文件
                for member in tar.getmembers():
                    if member.name.endswith(".pdf") or member.name.endswith(".nxml"):
                        member.name = os.path.basename(
                            member.name)  # 去除原有的目录层级
                        tar.extract(member, path=extract_folder)

            # 记录元数据
            metadata_list.append({
                "pmcid": f"PMC{pmcid}",
                "ftp_source": ftp_link,
                "local_folder": extract_folder
            })

            # 清理原始的压缩包以节省空间
            os.remove(tgz_filename)
            print(f"  ✅ 下载并解压完成: {extract_folder}")

            # 遵守 NCBI 爬虫规范（每秒不超过 3 次请求）
            time.sleep(0.5)

        except Exception as e:
            print(f"  ❌ 处理 PMC{pmcid} 时出错: {e}")

    # 保存元数据
    metadata_path = os.path.join(SAVE_DIR, "pmc_metadata.json")
    with open(metadata_path, 'w', encoding='utf-8') as f:
        json.dump(metadata_list, f, ensure_ascii=False, indent=4)

    print(f"\n全部完成！文件保存在 '{SAVE_DIR}'。每个文件夹内包含原始 PDF 和 JATS XML。")


if __name__ == "__main__":
    fetch_pmc_oa_papers()
