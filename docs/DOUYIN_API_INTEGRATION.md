# Douyin API Integration Plan

版本：v0.1  
日期：2026-05-14  
目标：把抖音公开视频检索接入 MIRA 的 creator/video ingest 流程，支撑“检索视频相关功能”，同时保持合规、可降级和可替换。

## 1. 结论

MIRA 需要两类抖音能力，它们权限和用途不同：

| 能力 | 官方接口 | Token | Scope / 权限 | MIRA 用途 |
|---|---|---|---|---|
| 抖音视频搜索 | `GET https://open.douyin.com/dy_open_api/v2/search/video/` | `client_token` | `aweme.dy.video_search_v2`，抖音视频垂搜（对外） | 用关键词发现公开风格/妆容/穿搭视频，填充 creator source videos |
| 查询授权账号视频列表 | `GET /video/list/` | 用户 OAuth `access_token` | `video.list`，需要用户授权 | 后续让已授权博主或用户导入自己账号视频 |
| 查询视频基础信息 | `POST https://open.douyin.com/api/douyin/v1/video/video_basic_info/` | 用户 OAuth `access_token` | `posting.behavior` | 只查询 access_token 对应用户上传的视频基础信息 |

优先级：先做“视频搜索 -> ingest -> 本地 creator 库”的后台能力；OAuth 授权账号导入放到第二阶段。

## 2. 官方文档摘录

截至 2026-05-14：

- 抖音视频搜索用于“用户输入搜索词后，获取抖音视频相关内容的搜索结果信息”，HTTP URL 是 `https://open.douyin.com/dy_open_api/v2/search/video/`，Method 为 `GET`，Scope 为 `aweme.dy.video_search_v2`。
- 视频搜索请求头需要 `access-token`，该 token 来自 `https://open.douyin.com/oauth/client_token/`。
- `client_token` 用于不需要用户授权的接口，有效期 2 小时；官方提示不要频繁调用 token 接口。
- 视频搜索支持 `keyword`、`count`、`cursor`、`device_id`、`publish_time`、`sort_type`、`search_id` 等参数。
- 查询授权账号视频列表的 Scope 是 `video.list`，需要用户授权，用于分页获取用户所有视频数据；官方说明目前暂不支持时间过滤。
- 查询视频基础信息接口需要用户授权，只能查询 access_token 对应用户上传的视频。

参考链接：

- [抖音视频搜索](https://developer.open-douyin.com/docs/resource/zh-CN/dop/develop/openapi/douyin-search-capability/aweme-dy-video-search)
- [生成 client_token](https://developer.open-douyin.com/docs/resource/zh-CN/dop/develop/openapi/account-permission/client-token)
- [查询授权账号视频列表](https://open.douyin.com/platform/resource/docs/openapi/video-management/douyin/search-video/account-video-list)
- [查询视频基础信息](https://developer.open-douyin.com/docs/resource/zh-CN/dop/develop/openapi/video-management/posting-task/video-basic-info)

## 3. 系统设计

```mermaid
flowchart TD
  Cron["Ingest Job / Admin Trigger"] --> Token["DouyinTokenService"]
  Token --> Search["DouyinVideoSearchClient"]
  Search --> Normalize["Normalize DouyinVideoSearchResult"]
  Normalize --> Store["creator_source_videos"]
  Store --> Parser["creator_ingest_service"]
  Parser --> Embedding["Generate tags + embeddings"]
  Embedding --> CreatorDB["creators / creator_matches"]
  CreatorDB --> Mirror["Mirror Match Agent"]
```

## 4. Backend Modules

新增或扩展：

| 模块 | 职责 |
|---|---|
| `apps/api/app/services/douyin_token_service.py` | 获取并缓存 client_token；过期前刷新；禁止把 token 写入日志 |
| `apps/api/app/services/douyin_client.py` | 封装视频搜索、错误码映射、分页、限流和重试 |
| `apps/api/app/services/douyin_ingest_service.py` | 把搜索结果写入 `creator_source_videos`，去重并触发后续解析 |
| `apps/api/app/repositories/creator_source_video_repository.py` | 存储外部视频元数据 |
| `apps/api/scripts/ingest_douyin_videos.py` | 本地/后台执行入口，传入关键词、页数和排序方式 |

## 5. Environment Variables

```env
MIRA_DOUYIN_CLIENT_KEY=
MIRA_DOUYIN_CLIENT_SECRET=
MIRA_DOUYIN_SEARCH_ENABLED=false
MIRA_DOUYIN_SEARCH_DEFAULT_COUNT=10
MIRA_DOUYIN_SEARCH_MAX_PAGES=3
MIRA_DOUYIN_DEVICE_ID_SEED=12345
```

密钥只放后端环境变量，不进入前端，不进入 repo。

## 6. Normalized Video Shape

```ts
type DouyinSourceVideo = {
  platform: "douyin";
  external_video_id: string;
  title?: string;
  cover_url?: string;
  video_url?: string;
  author_nickname?: string;
  author_avatar_url?: string;
  statistics: {
    digg_count?: number;
    comment_count?: number;
    share_count?: number;
  };
  search_keyword: string;
  source_api: "dy_open_api.search.video";
  raw_payload?: Record<string, unknown>;
};
```

## 7. Query Strategy For MIRA

第一批关键词不要追求全量，而是围绕 MIRA 的风格域建小而准的种子：

- `低饱和通勤妆`
- `清透自然妆`
- `普通女生变美思路`
- `日常通勤穿搭`
- `圆脸低饱和妆容`
- `敏感肌底妆`
- `港风通勤穿搭`
- `面试妆容`

每个关键词默认拉取 1-3 页，按综合排序和最新发布各取一轮。ingest 只保存公开元数据和链接，不下载视频。

## 8. Safety And Compliance

- 不使用非官方网页爬虫作为默认路径。
- 不保存 access token、client secret 或完整授权响应。
- 不把公开视频当作身份识别数据，只提取风格标签、可学习点、内容主题和公开统计。
- 对 creator 输出继续使用“可参考妆容结构/风格表达”，禁止说“用户长得像某博主”。
- 官方接口返回 quota 或权限错误时，任务降级到本地 seed creator 数据，不阻断用户分析。

## 9. Implementation Milestones

1. 申请抖音开放平台视频搜索权限。
2. 添加 `creator_source_videos` 表和本地 repository。
3. 实现 client_token 缓存。
4. 实现视频搜索客户端和错误码映射。
5. 写入 ingest 脚本，先用关键词手动跑通。
6. 把 ingest 结果接到现有 `creator_ingest_service`，生成 creator seed/embedding。
7. Mirror Match Agent 从 `creators` 检索真实抖音来源博主。

## 10. Risks

| 风险 | 影响 | 缓解 |
|---|---|---|
| 权限审批失败或等待时间长 | 不能按期接入真实搜索 | 保留本地 seed 和手动导入 CSV/JSON |
| quota 不足 | 批量 ingest 不稳定 | 加缓存、去重、低频后台任务 |
| 返回字段变化 | ingest 失败 | `douyin_client` 做 schema 容错，保存去敏 raw payload |
| OAuth 范围误用 | 合规风险 | 第一阶段不做个人授权视频列表，只做 client_token 公开视频搜索 |
