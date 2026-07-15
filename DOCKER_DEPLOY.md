# 高考志愿填报 · Docker 部署指南（LLM + RAG 版）

## 这是什么

**GaoKaoApp_RAG 分支** 的容器化版本：业务推荐接口全部走 **DeepSeek + RAG 混合检索**，不再读 mock 假数据；auth/profile 走 MySQL。

## 架构

```
┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
│ frontend │──▶│  backend │──▶│  qdrant  │   │  mysql   │
│  Nginx   │   │ FastAPI  │   │ RAG 向量 │   │ 用户体系 │
│  Vue     │   │ BGE-m3   │   └──────────┘   └──────────┘
│  :80     │   │ Reranker │        ▲              ▲
└──────────┘   │ DeepSeek │        │              │
               │  :8000   │────────┴──────────────┘
               └──────────┘
```

## 前置条件

1. **Docker Desktop** 已安装（支持 compose v2）
2. **模型权重**（宿主机路径）：
   - `backend/models/bge-m3/`（约 4.3 GB）
   - `backend/models/bge-reranker-v2-m3/`（约 2.1 GB）
   - 缺失会被 bootstrap 脚本拦下来提示
3. **知识库**：`高考志愿填报数据库/` 目录已在项目根（本仓库自带）
4. **DeepSeek API Key**：https://platform.deepseek.com/api_keys

## 一键部署

```bash
# 1. 准备 .env
cp .env.docker .env
vim .env      # 填 DEEPSEEK_API_KEY / JWT_SECRET / SMTP_* / MYSQL_ROOT_PASSWORD

# 2. 一键启动 + 灌库
./docker_bootstrap.sh
```

跑完约 15–25 分钟（首次镜像构建 5–10 min + RAG 灌库 5–15 min）。

## 分步骤操作

```bash
./docker_bootstrap.sh up       # 只 build + up，不灌库
./docker_bootstrap.sh ingest   # 只跑一次 RAG 灌库（脚本幂等，重跑不会重复入库）
./docker_bootstrap.sh logs     # 跟 backend 日志
./docker_bootstrap.sh down     # 停止所有服务
```

## 访问入口

| 服务         | 地址                                     | 说明                    |
|--------------|------------------------------------------|-------------------------|
| 前端主站     | http://127.0.0.1                         | 用户界面                |
| 后端健康检查 | http://127.0.0.1/api/v1/health           | 应返回 `{status: ok}`   |
| Swagger      | http://127.0.0.1:8000/docs（本地）       | 仅 127.0.0.1 可达       |
| Qdrant UI    | http://127.0.0.1:6333/dashboard          | 查看向量库/collection   |

## 关键实现细节

- **模型不打进镜像**：`backend/models/` 通过 volume 只读挂进 `/app/models`，避免 6.4 GB 镜像
- **CPU 推理**：容器里没有 MPS/CUDA，`DEVICE=cpu`；`RAG_EMBED_BATCH_SIZE=4` 保守设置
- **CPU-only torch**：Dockerfile 显式指向 `download.pytorch.org/whl/cpu`，避免拉 CUDA 轮子
- **业务接口无 mock 兜底**：`LLM_FALLBACK_TO_MOCK=false`，LLM 出错直接 502，符合生产语义
- **RAG 灌库幂等**：`stable_id = md5(source::chunk_index)`，同源重跑覆盖同 id 不产生脏数据

## 常见问题

**Q：backend 60 秒起不来？**
- 首次启动要 load 6.4 GB 模型到内存，慢是正常的。看 `docker compose logs backend` 是否卡在 `[BGE-M3] Loading` —— 是的话再等 1–2 分钟。

**Q：想改 RAG top-k？**
- 编辑 `.env` 加 `RAG_TOP_K_RERANK=20`（等），或直接改 `docker-compose.yml` environment 段。

**Q：MySQL 密码搞错了怎么办？**
- `docker compose down -v` 清 volume 后重来（会丢用户数据）。

**Q：怎么切回 mock 模式？**
- 这版就是 RAG 生产版，切 mock 用 `GaoKaoAPP_noRAG` 或 `BeiJing_only` 分支。
