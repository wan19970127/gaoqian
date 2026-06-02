# A 股量化工作台

这是一个面向 A 股日频/中低频研究的本地 Python 量化工作台。项目目标不是直接实盘，而是先用真实历史行情、公告/新闻证据和可替换 LLM 做策略学习、验证、回测和纸面组合复盘。

## 投资和策略背景

本项目来自一轮围绕中国市场量化交易学习的设计会话。约束和偏好如下：

- 市场范围：优先 A 股，港股通预留接口。
- 资金假设：约 50 万人民币。
- 频率：日频信号，不做高频、tick、分钟级或日内交易。
- 数据原则：历史回测必须使用真实历史行情交易数据，不使用自造 mock 行情调参。
- 策略方向：AI 报告因子做主干，经典多因子做增强，风控否决优先于买入。
- 执行方式：先纸面组合和历史回测，不接券商实盘下单。
- LLM：通过模型适配层接入，不绑定单一厂商。

## 已确认的数据源取舍

### 历史行情

默认历史行情源使用 BaoStock。

原因：

- 东财/AkShare 的东财 `push2his.eastmoney.com` 链路在当前环境下多次出现代理断开、反爬或 HTML 响应。
- BaoStock 在当前机器上真实下载成功，适合作为免费 A 股日频历史 K 线默认源。
- AkShare 仍保留，用作补充行情、热度或其他可用数据源。

### 公告和新闻

- 公告源：巨潮资讯，用于上市公司公告事实证据。
- 新闻源：配置化 RSS 新闻源，默认提供 RSSHub 的财联社相关入口。
- 新闻源默认只在命令行显式开启，避免回测时无意中大量请求外部源。

## 当前能力

- 配置加载：`quant_workbench/config/default.yaml`
- 历史行情下载：
  - BaoStock 默认历史行情下载
  - AkShare 历史行情下载保留
- 本地历史数据仓库：
  - `daily_bars.csv`
  - `stock_infos.csv`
  - `index_bars.csv`
- 策略流水线：
  - 全 A 股票池过滤
  - 候选池生成
  - AI 报告因子评分
  - 经典因子增强
  - 流动性/可交易性评分
  - 风控否决
  - 目标组合构建
- 多日历史回测：
  - T 日生成信号
  - T+1 开盘调仓
  - 收盘盯市
  - 纸面交易账本
  - 净值曲线、交易流水和绩效指标输出
- LLM：
  - Mock LLM 默认用于测试和离线开发
  - OpenAI-compatible provider 可通过配置接真实模型
- 证据源：
  - 巨潮公告
  - 配置化 RSS 新闻源

## 安装

```powershell
python -m pip install -e ".[dev]"
python -m pip install baostock
```

`pyproject.toml` 已声明核心依赖，包括 `baostock`、`akshare`、`requests`、`pandas`、`numpy`、`pyyaml` 和 `pytest`。

## 配置

主配置文件：

```text
quant_workbench/config/default.yaml
```

关键配置：

```yaml
data:
  history_provider: "baostock"
  history_data_dir: "data/market"

llm:
  provider: "mock"
  openai_compatible:
    api_key: ""
    api_key_env: "OPENAI_API_KEY"
    base_url: "https://api.openai.com/v1"
    base_url_env: "OPENAI_BASE_URL"
    model: "gpt-4.1-mini"
    model_env: "OPENAI_MODEL"
    timeout: 60
```

如果要使用真实 LLM，把 `llm.provider` 改为：

```yaml
llm:
  provider: "openai-compatible"
```

然后可以在配置中填写 `api_key/base_url/model`，也可以通过环境变量提供：

```powershell
$env:OPENAI_API_KEY="你的 key"
$env:OPENAI_BASE_URL="你的 OpenAI-compatible base url"
$env:OPENAI_MODEL="你的模型名"
```

## 常用命令

### 下载 BaoStock 真实历史行情

```powershell
python scripts\download_baostock_history.py --start 2024-05-06 --end 2024-05-10 --tickers 000001.SZ,600000.SH,300059.SZ
```

默认写入配置中的：

```text
data/market
```

也可以手动指定：

```powershell
python scripts\download_baostock_history.py --start 2024-05-06 --end 2024-05-10 --tickers 000001.SZ,600000.SH --data-dir data\market_baostock_smoke
```

### 运行历史回测

```powershell
python scripts\run_backtest_history.py --start 2024-05-06 --end 2024-05-10
```

使用真实 LLM、巨潮公告和新闻源：

```powershell
python scripts\run_backtest_history.py --start 2024-05-06 --end 2024-05-10 --llm config --cninfo-announcements --news
```

回测输出：

- `backtest_summary_*.md`
- `backtest_metrics_*.json`
- `equity_curve_*.csv`
- `trades_*.csv`

## 已验证结果

当前已在本地验证：

- BaoStock 安装成功。
- BaoStock 真实下载 `000001.SZ,600000.SH,300059.SZ` 在 `2024-05-06 ~ 2024-05-10` 的 15 条真实日线成功。
- 使用上述真实历史行情跑通多日回测。
- 巨潮公告真实查询 `000001.SZ` 成功返回公告标题、日期和 PDF 链接。
- 全量测试通过：`119 passed`。

## 重要限制

- 当前 AI 报告因子默认仍是 `mock`，必须配置真实 OpenAI-compatible LLM 后才会调用真实模型。
- 新闻 RSS 源依赖公开服务，可能存在限流、不可用或结构变化，已设计为可配置替换。
- BaoStock 适合历史日频 K 线，不覆盖所有新闻、公告、资金流和盘口细节。
- 当前回测仍是学习验证版，不构成投资建议，也不应直接用于实盘自动交易。
- 港股通、QMT/EMT、真实券商下单均为后续扩展。

## 下一步路线

优先级建议：

1. 用 BaoStock 扩展到更大股票池和更长历史区间。
2. 接入真实 LLM，并把公告/新闻证据送入 AI 报告因子。
3. 增加 AI 报告缓存，确保同一输入可复现。
4. 增加行业/概念约束和组合风险暴露分析。
5. 增加更完整绩效评估：分年度收益、月度收益、胜率、持仓天数、成本拖累、基准超额曲线。
6. 后续再接 Tushare、QMT 或港股通数据/交易接口。

