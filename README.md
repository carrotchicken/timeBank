# 时间银行 · 社区互助养老与资源共享平台

基于时间银行的社区互助养老与资源共享平台，本科毕业设计项目。系统用“时间分”串联社区服务互助、闲置资源共享、社区商城、独居关怀和社区活动，包含老人、志愿者、管理员三类角色。

## 项目截图

| 老人端 · 服务互助 | 老人端 · 资源预约 |
|---|---|
| ![服务互助](img/老人-服务互助.png) | ![资源预约](img/老人-资源预约.png) |

| 老人端 · 时间分商城 | 老人端 · 互助年报 |
|---|---|
| ![时间分商城](img/老人-时间分商城.png) | ![互助年报](img/老人-互助年报.png) |

| 老人端 · AI 助手 | 志愿者 · 配送任务 |
|---|---|
| ![AI 助手](img/老人-AI助手.png) | ![配送任务](img/志愿者-时间分商城配送任务.png) |

| 管理端 · 数据看板 | 管理端 · 资源管理 |
|---|---|
| ![数据看板](img/管理员-数据看板.png) | ![资源管理](img/管理员-资源管理.png) |

> [查看全部 22 张功能截图 →](docs/screenshots.md)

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
├── docs/
│   └── screenshots.md       # 全部功能截图
├── img/                     # README / 截图展示图片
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
