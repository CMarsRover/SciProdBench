import os
import time
import requests
import yaml
import zipfile
from pathlib import Path


class MinerUClient:
    def __init__(self, config_path: str):
        # 读取 YAML 配置
        with open(config_path, 'r', encoding='utf-8') as f:
            self.config = yaml.safe_load(f)['mineru']

        self.api_base = self.config['api_base_url']
        self.headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.config['api_token']}"
        }

    def process_local_file(self, file_path: str, output_dir: str) -> bool:
        """
        处理单个本地文件：申请上传 -> PUT文件 -> 轮询结果 -> 下载并解压
        """
        file_path = Path(file_path)
        if not file_path.exists():
            print(f"[Error] 文件不存在: {file_path}")
            return False

        # 1. 申请上传链接
        print(f"[Info] 开始处理文件: {file_path.name}")
        batch_id, upload_url = self._apply_upload_url(file_path.name)
        if not batch_id or not upload_url:
            return False

        # 2. 上传物理文件
        if not self._upload_file(file_path, upload_url):
            return False

        # 3. 轮询等待解析完成
        print(f"[Info] 文件上传成功，开始轮询解析状态 (Batch ID: {batch_id})...")
        zip_url = self._poll_for_result(batch_id)
        if not zip_url:
            return False

        # 4. 下载并解压结果
        print(f"[Info] 解析完成！正在下载结果ZIP...")
        return self._download_and_extract(zip_url, output_dir, file_path.stem)

    def _apply_upload_url(self, file_name: str):
        url = f"{self.api_base}/file-urls/batch"
        payload = {
            "files": [{"name": file_name, "data_id": file_name}],
            "model_version": self.config['extract_params']['model_version'],
            "enable_formula": self.config['extract_params']['enable_formula'],
            "enable_table": self.config['extract_params']['enable_table'],
            "is_ocr": self.config['extract_params']['is_ocr']
        }

        try:
            res = requests.post(url, headers=self.headers, json=payload)
            res.raise_for_status()
            data = res.json()
            if data.get('code') == 0:
                return data['data']['batch_id'], data['data']['file_urls'][0]
            else:
                print(f"[Error] 申请上传链接失败: {data.get('msg')}")
        except Exception as e:
            print(f"[Error] 网络请求异常: {e}")
        return None, None

    def _upload_file(self, file_path: Path, upload_url: str) -> bool:
        try:
            with open(file_path, 'rb') as f:
                # 注意：官方文档提示上传时不需要 Content-Type
                res = requests.put(upload_url, data=f)
                if res.status_code == 200:
                    return True
                print(f"[Error] 文件上传失败，状态码: {res.status_code}")
        except Exception as e:
            print(f"[Error] 上传过程发生异常: {e}")
        return False

    def _poll_for_result(self, batch_id: str) -> str:
        url = f"{self.api_base}/extract-results/batch/{batch_id}"
        poll_interval = self.config['polling']['interval_seconds']
        max_retries = self.config['polling']['max_retries']

        for attempt in range(max_retries):
            try:
                res = requests.get(url, headers=self.headers)
                data = res.json()
                if data.get('code') == 0:
                    result_list = data['data']['extract_result']
                    if not result_list:
                        continue

                    task_info = result_list[0]
                    state = task_info.get('state')

                    if state == 'done':
                        return task_info.get('full_zip_url')
                    elif state == 'failed':
                        print(f"[Error] 解析失败: {task_info.get('err_msg')}")
                        return None
                    else:
                        print(
                            f"  ...状态: {state}, 正在解析中 (已等待 {attempt * poll_interval}s)")
            except Exception as e:
                print(f"[Warning] 轮询请求异常: {e}")

            time.sleep(poll_interval)

        print("[Error] 轮询超时！")
        return None

    def _download_and_extract(self, zip_url: str, output_base_dir: str, task_name: str) -> bool:
        try:
            res = requests.get(zip_url, stream=True)
            res.raise_for_status()

            # 创建特定于这篇 PDF 的输出目录
            target_dir = Path(output_base_dir) / task_name
            target_dir.mkdir(parents=True, exist_ok=True)

            zip_path = target_dir / "result.zip"
            with open(zip_path, 'wb') as f:
                for chunk in res.iter_content(chunk_size=8192):
                    f.write(chunk)

            # 解压
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                zip_ref.extractall(target_dir)

            # 删除遗留的压缩包
            zip_path.unlink()
            print(f"[Success] 结果已保存在: {target_dir}")
            return True
        except Exception as e:
            print(f"[Error] 下载或解压失败: {e}")
            return False
