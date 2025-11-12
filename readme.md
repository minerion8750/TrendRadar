# Hotstore – 热榜元数据冷存库

Hotstore 是一套针对热点榜单的长期冷存和再分析系统。它遵循“先全量采集、后离线筛选”的理念，通过 Bronze/Silver/Gold 三层架构保存原始元数据、规范化数据以及研究指标，帮助研究者在几年后重新打标签、重算指标或按新主题检索历史热点。

## ✨ 核心特性

- **关键词中立采集**：抓取阶段只做基础去重与元数据清洗，关键词仅作为标签，保留未来重打的可能。
- **分层数据湖**：Bronze 记录原始抓取，Silver 提供规范化与跨源去重结果，Gold 输出指标与主题聚合。
- **强元数据可复现**：每条记录携带关键词词本哈希、适配器版本、仓库 commit 等指纹信息。
- **多形态索引**：支持 SQLite FTS5 全文索引，并预留向量索引元信息接口。
- **部署友好**：提供 Typer CLI、Makefile、Docker 与 GitHub Actions 示例，一键完成全链路运行。

## 📁 目录结构

```
repo/
  configs/
    config.yaml            # 全局配置示例
    keywords.yaml          # 关键词词本（仅用于打标签）
    sources.yaml           # 数据源注册表
    sample_data/           # 演示用静态数据
  src/hotstore/
    collectors/            # 采集适配器（RSS、HTML、Mock）
    pipelines/             # bronze/silver/gold/retag/validate
    indexing/              # FTS 与向量索引构建
    utils/                 # 通用工具
    cli.py                 # Typer 入口
    schemas.py             # Pydantic 数据模型
  output/
    raw/                   # Bronze 分区（按天 JSONL）
    silver/                # Silver 分区（Parquet）
    gold/                  # Gold 指标与主题
    meta/                  # run_meta、状态表、索引文件
    logs/
  docker/
    Dockerfile
    docker-compose.yml
  tests/
  Makefile
```

## 🚀 快速开始

1. **安装依赖**

   ```bash
   pip install -e .[dev]
   ```

2. **运行采集 + 处理流水线**

   ```bash
   make setup   # 可选：安装依赖 & 初始化
   make crawl   # hotstore crawl ...
   make silver  # hotstore to-silver --date <today>
   make gold    # hotstore to-gold --date-range <start:end>
   ```

   默认配置会使用 `configs/sources.yaml` 中的 Mock/RSS/HTML 演示源，输出样例数据到 `output/`。

3. **查看验证报告**

   ```bash
   hotstore validate
   ```

## 🧭 CLI 指令

> 📎 **依赖提醒**：未安装 pandas/pyarrow 等列式依赖时，流水线会自动退化到 JSONL 输出，依旧保留字段与 schema。

| 命令 | 功能 | 示例 |
| --- | --- | --- |
| `hotstore crawl` | 聚合所有启用源写入 Bronze | `hotstore crawl --sources all --top-k 50` |
| `hotstore to-silver` | 指定日期的 Bronze → Silver | `hotstore to-silver --date 2024-05-01` |
| `hotstore to-gold` | 计算研究指标与主题 | `hotstore to-gold --date-range 2024-05-01:2024-05-07` |
| `hotstore retag` | 对 Silver 重新打标签（生成新版本） | `hotstore retag --date-range 2024-05-01:2024-05-07 --keywords-file configs/keywords.yaml` |
| `hotstore reindex-fts` | 使用 Silver 构建 SQLite FTS5 | `hotstore reindex-fts --date-range 2024-05-01:2024-05-07` |
| `hotstore reindex-vectors` | 记录向量索引元信息（占位实现） | `hotstore reindex-vectors --date-range 2024-05-01:2024-05-07 --embedder-name e5-small` |
| `hotstore validate` | 检查最近一次运行及分区结构 | `hotstore validate` |

## 🧱 数据层字段

### Bronze（`output/raw/date=YYYY-MM-DD/*.jsonl`）

| 字段 | 描述 |
| --- | --- |
| `id` | sha1(platform + canonical_url 或标题) 稳定 ID |
| `platform` | 平台标识，例如 `ExampleRSS` |
| `title` / `url` / `canonical_url` | 原始标题、URL 与规范化 URL |
| `rank` / `category` / `hot_value` | 榜单排名、分类、热度值 |
| `fetch_time` | UTC ISO8601 抓取时间 |
| `publish_time` | 发布时间（如可获取） |
| `first_seen` / `last_seen` / `seen_count` | 生命周期信息 |
| `is_new` | 本批是否首次出现 |
| `matched_keywords` | 标签列表（来源于 `keywords.yaml`） |
| `keyword_dict_version` | 关键词词本哈希 |
| `source_adapter_version` | 适配器版本 |
| `code_commit_sha` | 仓库当前 commit |
| `notes` | 附加元数据（含 collector id） |

### Silver（`output/silver/date=YYYY-MM-DD/silver_*.parquet`）

在 Bronze 基础上新增：`source_name`、`source_section`、`site_name`、`summary`（可选）、`lang`、`day`（分区列），并完成跨源去重。

### Gold（`output/gold/*.parquet`）

包含指标字段：`score_rank_norm`、`score_freq`、`score_hot_norm`、`score_total`、`platform_coverage`、`persistence_hours`，以及按关键词簇汇总的 `topics`。元信息记录在 `output/gold/gold_meta.json`。

## 🧪 测试

- `pytest`：覆盖 Mock 采集器、去重逻辑与指标计算。
- `ruff`、`black`、`mypy`：静态检查与格式约束。

运行全部检查：

```bash
make lint
make test
```

## 🐳 Docker 与调度

- `docker/Dockerfile` 基于 `python:3.11-slim`，默认时区 `Australia/Melbourne`。
- `docker-compose.yml` 包含 `crawler`、`silver-job`、`gold-job` 服务，可配合 cron 容器或 host 调度。
- `.github/workflows/crawl.yml` 提供 GitHub Actions 定时抓取模板（每 30 分钟触发）。

## 🔍 可检索性与再分析

- `hotstore reindex-fts` 构建 SQLite FTS5 索引，可用 `sqlite3` 查询：
  ```sql
  SELECT title, source FROM fts_items WHERE fts_items MATCH '示例';
  ```
- 向量索引通过 `hotstore reindex-vectors` 记录嵌入器名称与参数，未来可集成 FAISS/Annoy 进行语义召回。

## 📜 合规说明

- 默认只存储公开可抓取的标题、URL 与开放摘要，不抓取受版权保护的正文。
- `sources.yaml` 中可按站点设置 `allow_summary_fetch`，对不允许的源保持关闭。
- 所有运行都会生成结构化日志与 `run_meta`，便于追踪抓取口径与参数。

## 🙋 常见问题

1. **如何添加新来源？** 在 `src/hotstore/collectors/` 下实现新的 `BaseCollector`，并在 `sources.yaml` 注册。
2. **如何重打标签？** 使用 `hotstore retag --date-range ... --keywords-file ...` 生成新的标签版本，保存在 `output/silver/retag/<hash>/`。
3. **如何自定义指标权重？** `hotstore to-gold --weights 0.5,0.4,0.1` 即可。
4. **是否可以对接真实 RSS/HTML？** 可以，将 `options` 中的 `feed_path`/`page_path` 改为真实地址或配置 HTTP 代理即可。

## 📄 许可证

GPL-3.0。
