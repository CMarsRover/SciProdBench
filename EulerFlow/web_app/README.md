# EulerFlow WebUI

本地研究界面：输入问题、选择 single 或 multi 配置、查看研究计划和轨迹，点击 Worker 卡片打开子任务运行详情。计算沙箱面板只读展示真实执行的代码、标准输出、错误、退出码和已取回的任务文件。

## 启动

先按 EulerFlow 根目录说明配置模型、搜索服务和 Docker。由 `EulerFlow/` 执行：

```bash
uv sync --project .. --extra harness --extra sandbox-docker
cd web_app/frontend
npm ci
npm run build
cd ../..
uv run --project .. python -m web_app.main
```

打开 `http://127.0.0.1:8000`。后端从 `web_app/frontend/dist` 提供构建后的页面；开发前端可用 `npm run dev`，请求通过 Vite 代理到本地后端。

服务地址和开发重载可通过 `EULERFLOW_HOST`、`EULERFLOW_PORT`、`EULERFLOW_DEBUG` 配置；默认只监听 `127.0.0.1`。

可选配置：

- `config/agent_baseline_search.yaml`：single 搜索基线。
- `config/agent_multi_deep_research.yaml`：multi 研究。
- `config/euler_deep_research_compute_docker.yaml`：multi 研究与 Docker 计算。
- `config/agent_multi_deep_research_compute.yaml`：multi 研究与 E2B 计算，需要安装并配置 E2B extra。

Web 服务逐个执行任务，并发提交按顺序等待。停止等待中的任务会取消排队；运行中的任务完成资源清理后，下一任务才会开始。该入口用于交互展示，论文实验仍使用命令行入口。

## 沙箱与文件

打开顶部“计算沙箱”面板，查看当前任务的真实记录。没有执行记录时显示空状态；single 搜索任务可以没有沙箱。运行时自动更新，任务完成后可点击刷新读取已回收的文件。

代码与输出不能在页面中编辑或执行。支持文本和 PNG 预览，其他格式以附件下载。每次最多展示最近 200 项执行和 100 个文件；输出字段最多 64 KiB，单文件下载上限 16 MiB。超出预览限额的文件可在大小允许时下载。

每个任务使用独立的日志、沙箱登记和产物目录。页面只读取该任务已复制到本机的文件，不接受服务器任意路径，也不提供终端、容器管理和原始上下文调试面板。

## 验证

```bash
uv sync --project .. --extra harness --extra sandbox-docker --extra dev
uv run --project .. pytest -p no:cacheprovider web_app/tests
cd web_app/frontend
npm test
npm run build
```

这些测试使用离线记录和 mock，不调用模型或搜索 API。真实 Docker/模型运行需要另行提供运行环境和配置。
