# MIRA：AI 风格镜

MIRA 是一个面向妆造、穿搭和内容创作者参考的 AI 风格分析系统。用户上传一张照片并填写偏好问卷后，系统会通过多 Agent 工作流生成一份可解释的「风格档案」，包括风格方向、妆造步骤、相近创作者、穿搭蓝图、推荐单品和安全提示。

这个仓库是字节全栈挑战项目，也按作品集标准整理：前端有可演示的完整工作台，后端有可运行的 FastAPI 接口、任务轮询、Agent Trace、Mock/真实模型两种模式，以及 Supabase/R2 的生产化预留。

## 核心能力

- **照片 + 问卷输入**：支持 JPG、PNG、WEBP 图片上传，并收集肤质、预算、场景、妆造经验和避雷偏好。
- **多 Agent 分析流程**：编排视觉分析、风格匹配、创作者参考、妆造建议、评审与记忆总结。
- **可解释进度**：前端展示五段式任务进度，后端提供 `/api/trace/{task_id}` 查看 Agent 执行轨迹。
- **风格档案输出**：生成主风格、关键词、穿搭色彩/版型/材质、妆造步骤、推荐单品和风险提示。
- **Demo 友好**：没有真实服务密钥时默认走 `mock` 模式，可直接本地演示完整链路。
- **生产化预留**：保留 Supabase Postgres、pgvector、Cloudflare R2、OpenAI 兼容模型网关等接入点。

## 技术栈

- **前端**：Next.js App Router、React、Tailwind CSS、lucide-react
- **后端**：FastAPI、Pydantic、LangGraph
- **数据库目标**：Supabase Postgres + pgvector
- **存储目标**：Cloudflare R2；本地 MVP 使用本地文件存储
- **模型目标**：OpenAI 兼容 Responses API，默认模型配置见 `.env.example`
- **测试与验证**：Pytest、TypeScript typecheck、Next.js build

## 仓库结构

```text
.
├─ apps/
│  ├─ api/                 # FastAPI 后端、Agent 编排、测试与脚本
│  └─ web/                 # Next.js 前端应用
├─ docs/                   # 产品、架构、API、数据模型和外部服务文档
├─ supabase/               # Supabase SQL migration
├─ public/                 # 公共静态资源
├─ .env.example            # 本地/生产环境变量示例
├─ package.json            # 根工作区脚本
└─ README.md
```

## 本地启动

### 1. 克隆并安装前端依赖

```powershell
git clone https://github.com/liu66-qing/MIRA.git
cd MIRA
copy .env.example .env.local
npm install
```

### 2. 安装后端依赖

```powershell
cd apps\api
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
cd ..\..
```

### 3. 启动服务

分别打开两个终端：

```powershell
npm run dev:api
```

```powershell
npm run dev:web
```

访问：

- 前端工作台：http://127.0.0.1:3000/mirror-studio
- API 文档：http://127.0.0.1:8000/docs

## 环境变量

项目默认可以在 `mock` 模式下运行，不需要真实密钥。关键配置如下：

```dotenv
MIRA_LLM_MODE=mock
MIRA_OPENAI_API_KEY=
MIRA_OPENAI_BASE_URL=
MIRA_LLM_MODEL=gpt-5.5
NEXT_PUBLIC_MIRA_API_URL=http://127.0.0.1:8000
```

如需接入真实模型服务，将 `MIRA_LLM_MODE` 改为 `openai`，并填写 `MIRA_OPENAI_API_KEY`、`MIRA_OPENAI_BASE_URL` 和模型名。Supabase、R2 的配置项也已写在 `.env.example` 中。

更多外部服务说明见 [docs/SETUP_EXTERNAL_SERVICES.md](docs/SETUP_EXTERNAL_SERVICES.md)。

## Demo 路径

1. 打开 `/mirror-studio`。
2. 点击「体验示例」可直接查看完整演示流程。
3. 或上传照片，填写问卷并提交。
4. 前端展示五段式生成进度。
5. 分析完成后点击火漆印，打开风格档案信纸。
6. 查看风格方向、穿搭蓝图、相近创作者、推荐单品与上手步骤。

## API 概览

主要接口：

- `POST /api/analyze`：上传图片和问卷，创建分析任务。
- `GET /api/result/{task_id}`：轮询任务状态和最终结果。
- `GET /api/trace/{task_id}`：查看 Agent 执行轨迹。
- `POST /api/feedback`：提交用户反馈。
- `GET /api/profile/{user_id}`：读取演示用户记忆。

兼容接口：

- `POST /api/v1/style-profile`
- `POST /api/v1/style-profile/cleanup`
- `GET /api/v1/diagnostics`

详细契约见 [docs/MIRA_API_SPEC.md](docs/MIRA_API_SPEC.md) 和 [docs/API_SPEC.md](docs/API_SPEC.md)。

## 验证命令

```powershell
npm run typecheck:web
npm run build:web
python -m pytest apps/api/tests
```

## 数据与隐私

- 本地 MVP 上传图片会写入 `apps/api/.local_uploads`。
- 响应中包含 `delete_after`，默认 72 小时后可清理。
- 生产环境建议使用私有对象存储、短期签名 URL、定期清理任务和严格的访问控制。
- `.env.local`、上传文件、运行时任务数据和本地缓存都已加入 `.gitignore`。

## 当前状态

- 前端：`/mirror-studio` 已具备可演示的完整工作台、响应式窄屏布局、进度面板和结果信纸。
- 后端：FastAPI + LangGraph MVP 可运行，支持 mock 模式和 OpenAI 兼容模型模式。
- 文档：仓库包含产品需求、技术设计、Agent 架构、API、数据模型和外部服务配置说明。

## 许可证

本项目使用 MIT License，详见 [LICENSE](LICENSE)。
