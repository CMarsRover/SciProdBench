# Deep Research × 本地 Docker 沙盒 — 对齐进度


## 1. 背景与目标

之前 compute-worker 的代码沙盒走的是 **E2B 云服务**。

这一轮要做的事情：**在不动现有 E2B 路径的前提下，新增一条本地 Docker 后端**，作为 E2B 的平行选项。

目标只有两条：

1. 切换后端 = 换一份配置文件，**prompt、middleware、worker 编排逻辑一行不改**。
2. compute-worker 在 Docker 后端上能用到的能力，与 E2B 完全等价。

---

## 2. 已完成事项

### 2.1 后端能力对齐

Docker 后端已经覆盖 E2B 后端的全部 worker 能力：

- 容器级隔离的 Linux 沙盒
- 跨工具调用持久的 `sandbox_id` 句柄
- Python kernel 的**内存状态保留**（对齐 E2B 的 IPython kernel 行为，上一步 fit 的模型下一步可以直接调用）
- Shell 命令执行
- 本地文件上传 / 沙盒文件下载
- 沙盒内互联网下载
- 空闲超时自动回收

### 2.2 接口契约对齐

Docker 后端暴露给 worker 的工具名、参数、返回字符串格式与 E2B 后端**逐字段一致**：

- `create_sandbox` / `run_command` / `run_python_code`
- `upload_file_from_local_to_sandbox`
- `download_file_from_internet_to_sandbox`
- `download_file_from_sandbox_to_local`

`/home/user` 用户目录约定、`INVALID_SANDBOX_IDS` 黑名单等隐式契约也都保留。

**直接后果**：

- compute-worker 的 prompt 不动
- outer planner 的 prompt 不动
- 所有 middleware 不动
- plan notes 注入 `sandbox_id=` 的路径不动

切后端只剩一个动作：指向新的 agent 配置文件。

### 2.3 运行时形态对齐

| 维度 | 状态 |
|---|---|
| sandbox_id 句柄生成与持久化 | 已对齐 |
| 多 sandbox 并存（端口/资源隔离） | 已对齐 |
| Kernel 长生命周期、变量状态保留 | 已对齐 |
| 文件 IO（本地 ⇄ 沙盒） | 已对齐 |
| 容器内 wget 出站下载 | 已对齐 |
| 工具调用自动续命（刷新过期时间） | 已对齐 |
| 后台超时回收 | 已对齐 |
| MCP server 重启后的沙盒 adopt | 已对齐（容器层；kernel 层在重启场景下会重建，约束已写明） |

### 2.4 镜像与依赖

按"数据分析 + 生信"场景预装好镜像：

- **数据分析**：numpy / pandas / pyarrow / scipy / statsmodels / scikit-learn / matplotlib / seaborn / plotly / networkx / tabulate / openpyxl
- **网络 IO**：requests / httpx / beautifulsoup4 / lxml
- **生信**：biopython / pyfaidx / pysam / pybedtools / gseapy + `bedtools` 系统二进制

镜像体积约 1.0–1.2GB，首次构建 5–8 分钟。包清单后续按需在镜像定义里扩展，不污染主项目依赖。

### 2.5 可运维性

- **资源限额**（内存 / CPU / 进程数）和**网络模式**（出站 / 离线）均通过环境变量调整，**不需要改任何配置文件**。
- 提供一键构建命令、一键全量清理命令。
- 调试入口对齐到 `docker ps` / `docker logs`，与 E2B dashboard 等价但本地化。

### 2.6 对现有 E2B 路径的影响

**零侵入**：E2B 后端的所有配置文件、MCP server、prompt 均未修改。E2B 路径与 Docker 路径互不干扰，可以随时来回切。
