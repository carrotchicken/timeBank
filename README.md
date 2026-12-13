# 时间银行 · 社区互助养老与资源共享平台

基于时间银行的社区互助养老与资源共享平台，本科毕业设计项目。系统用“时间分”串联社区服务互助、闲置资源共享、社区商城、独居关怀和社区活动，包含老人、志愿者、管理员三类角色。

## 项目截图

| 管理端 · AI 使用记录 | AI 对话详情 |
|---|---|
| ![管理端 AI 使用记录](img/管理员端用户AI使用记录.png) | ![用户 AI 聊天详情](img/用户AI聊天详情.png) |

> 更多功能截图可继续放入 `img/` 目录，并在本节补充展示。

## 技术栈

- **前端**：Vue 3 + TypeScript + Vite + Pinia + Vue Router + Element Plus + ECharts + Leaflet
- **后端**：Python FastAPI + SQLAlchemy + Pydantic + JWT + APScheduler + httpx
- **数据库**：MySQL 8.0（InnoDB、事务、行级锁、唯一索引）
- **外部服务**：DeepSeek（AI 助手）、天地图（地图 / 地理编码 / POI）

## 目录结构

```text
.
├── code/                    # 项目源代码
│   ├── backend/             # FastAPI 后端
│   ├── frontend/            # Vue3 前端
│   ├── database/            # 建库脚本与增量迁移脚本
│   └── README.md            # 功能、接口、数据库与运行说明
├── docx/
│   ├── 接口设计文档.md
│   └── 数据库设计文档.md
└── README.md
```

## 快速开始

详细步骤、演示账号、功能清单和数据库表说明见 [code/README.md](code/README.md)。

1. 安装 MySQL 8.0，执行 `code/database/time_bank.sql` 建库建表；
2. 启动后端：

   ```bash
   cd code/backend
   pip install -r requirements.txt
   python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
   ```

3. 启动前端：

   ```bash
   cd code/frontend
   npm install
   npm run dev
   ```

4. 浏览器访问 `http://localhost:5173`。

## 配置说明

项目中的 API Key 不写入代码仓库，请通过环境变量或本地 `.env.local` 配置：

- `DEEPSEEK_API_KEY`：后端 AI 助手密钥；
- `TIANDITU_KEY`：后端天地图地理编码密钥；
- 前端复制 `code/frontend/.env.example` 为 `.env.local`，填写 `VITE_TIANDITU_KEY`。

## 文档

- [接口设计文档](docx/接口设计文档.md)
- [数据库设计文档](docx/数据库设计文档.md)
- [项目详细说明](code/README.md)
