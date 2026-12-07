# A股宽度雷达 · TRIN / MCL

每天自动计算 **TRIN（阿姆氏指数）** 和 **MCL（麦克连摆动指标）**，用手机浏览器打开就能看，
柱状图 + 折线图，暗色仪表盘，可添加到手机桌面。

![图标](icon.png)

手机端效果（左 390px / 右 430px）：

![手机端](screenshots/mobile.png)

下半部分（PCR / 资金分层 / 席位持仓）：

![下半部分](screenshots/sections.png)

---

## 1. 它算什么

| 指标 | 公式 | 含义 |
|---|---|---|
| 红盘率 | 上涨家数 ÷ (上涨 + 下跌) | 市场普涨/普跌程度 |
| 家数比 | 上涨家数 ÷ 下跌家数 | 参与广度 |
| 金额比 | 涨股成交额 ÷ 跌股成交额 | 资金强度 |
| **TRIN** | 家数比 ÷ 金额比 | <0.8 偏多，0.8–1.2 中性，>1.2 偏空（放量下跌最空） |
| **量 TRIN** | 家数比 ÷ 成交量比 | 同 TRIN，但分母用「股数」；与额 TRIN 分叉时才说明涨的是高价/权重股 |
| ADV | 上涨家数 − 下跌家数 | 宽度原始值 |
| **MCL** | EMA19(ADV) − EMA39(ADV) | >0 多头，<0 空头 |
| MMA | EMA10(MCL) | MCL 的慢线，判断拐点 |
| 涨停/跌停 | 按板块涨跌幅限制推算 | 情绪温度（近似值） |

指标参数（EMA19 / EMA39）与常见软件一致，可在 `scripts/build_history.py` 里用
`--fast/--slow` 调整，或直接改 `scripts/core.py` 的 `compute_indicators`。
EMA 用 `alpha = 2/(n+1)`，与通达信 / 同花顺的 `EMA()` 相同。

数据：东方财富公开行情，样本为沪深京 A 股（含 ST，剔除停牌），收盘后更新。

### 板块资金流（页面下方副图）

选一个板块（共 992 个：行业 496 + 概念 496），看它和**大盘**的对比：

- **板块 vs 上证**：板块指数与上证指数以区间起点 = 100 归一化，看相对强弱
- **相对资金强度 R**：`R = 板块主力净占比(%) − 大盘主力净占比(%)`
  - R 上穿 0 轴 = 资金相对转强：哪怕大盘在净流出，只要这个板块流入更强，R 照样上穿
  - 柱状图是板块当日主力净流入（亿元），红=流入、绿=流出；右轴是 R
- 大盘口径 = 沪市（1.000001）+ 深市（0.399106）主力净流入 ÷ 成交额
- **板块热力榜**：按净流入 / 当日 R / 近 5 日累计净流入三种排序，默认显示前 10 + 后 10，可展开全部 992 个；点任意一行即切换到该板块看副图。摘要里还会给出“近 5 日累计净流入”，单日数字噪音大，5 日累计更能看出资金是不是持续流入

数据来自东方财富板块资金流接口，由 `scripts/build_sectors.py`（全量回补）或
`scripts/sectors_daily.py`（每日增量，约 12 个请求）生成 `data/sectors.js`
（默认最近 60 个交易日；行业 + 概念共约 990 个板块，缓存放在 `data/seccache/`，不入库）。

### 期权情绪 PCR

- **成交量 PCR / 持仓量 PCR**：认沽 ÷ 认购，100 = 多空均衡，>100 看跌期权更活跃
- **20 日 z-score**：PCR 相对近 20 日的偏离程度，|z| ≥ 2 视为情绪突变
- 口径：沪市各标的的认沽、认购**分别加总后再相除**，不是各品种 PCR 取平均
- `scripts/build_pcr.py` → `data/pcr.js`（90 个交易日，缓存 `data/pcrcache/`）

### 资金分层（大资金 vs 散户）

- 大资金 = 超大单 + 大单，散户 = 中单 + 小单，沪深两市相加
- 四档净流入**恒为镜像**（每笔成交一买一卖，加总为 0），所以这张图看的是
  **方向与持续性**（黄线 = 大资金 5 日均），不是两侧同时扩张
- `scripts/build_flow.py` → `data/flow.js`

### 席位持仓（股指期货前 20 会员）

- 净多单 = Σ前 20 会员持买单量 − Σ持卖单量（IF / IH / IC / IM 分开，单位：手）
- 为负是常态：机构持股票多头时会在期货开空对冲，**看变化和背离**，别把「净空单增加」直接当看空
- `scripts/build_seats.py` → `data/seats.js`（90 个交易日，缓存 `data/seatcache/`）

---

## 2. 三种用法

### 方式 A：部署到网上（推荐，手机随时看）

免费、无需服务器，GitHub Pages + GitHub Actions：

1. 在 GitHub 新建一个仓库（Public 即可），把本目录所有文件传上去；
2. 仓库 **Settings → Pages** → Source 选 `Deploy from a branch`，分支 `main`，目录 `/ (root)`，保存；
3. 仓库 **Actions** 页面 → 选「每日更新宽度数据」→ **Run workflow**，`mode` 填 `build`，跑一次全量回补（约 5–10 分钟）；
4. 之后每个交易日北京时间 15:30 自动更新，手机打开 `https://<你的用户名>.github.io/<仓库名>/`。

> 第一次 `build` 完成后，`data/history.js` 才有数据，页面才有内容。
> 在手机 Safari / Chrome 里「添加到主屏幕」，就是一个独立 App。

其它免费静态托管（Cloudflare Pages、Vercel、Netlify）同理：每天手动触发一次
`python scripts/daily_update.py` 并提交 `data/` 即可。

### 方式 B：本机跑，手机连同一个 Wi-Fi

```bash
python scripts/build_history.py     # 首次：全量回补，约 5-10 分钟
python scripts/serve.py             # 启动，默认 8080 端口
```

启动后终端会打印手机可访问的地址，例如 `http://192.168.1.8:8080`。
页面右上角 **⟳** 按钮会实时抓一次当日快照并重算，交易时段也能看盘中宽度。

### 方式 C：只当静态文件

`data/history.js` 已经是完整数据，把整个目录双击 `index.html` 也能打开
（没有刷新按钮的联网功能，其余都正常）。

### 方式 D：每天一条命令 + 推送到微信

本地把更新和推送串起来（推荐配合 Windows「任务计划程序」在每个交易日 15:35 跑一次）：

```bash
python scripts/update_all.py --push
```

`update_all.py` 会依次更新宽度 / 板块资金流 / 期权 PCR / 资金分层 / 席位持仓，
最后调用 `push.py` 把当天结论发到微信。

**推送怎么配（PushPlus，2 分钟）**：

1. 微信里搜公众号「pushplus 推送加」→ 关注 → 菜单「发送消息」→ 拿到一串 token；
2. 把 token 写进项目根目录的 `.push_token` 文件（一行，已加进 .gitignore），
   或者设置环境变量 `PUSH_TOKEN`：
   ```powershell
   setx PUSH_TOKEN "你的token"     # Windows，之后新开的终端生效
   ```
3. 先试试：`python scripts/push.py --test`，微信收到消息就通了；
   `python scripts/push.py --dry-run` 可以先看文案不发送。

> 也支持 **Server酱**：token 以 `SCT` 开头就自动走 `sctapi.ftqq.com`。
> 想改推送内容，只改 `scripts/push.py` 里的 `compose()` 一个函数。

**不想每周手动跑？** 用 Windows 任务计划程序，每个交易日 15:35 自动更新 + 推送：

```powershell
schtasks /create /tn "宽度雷达" /tr "python -u \"E:\天科大\24183107 考逸\trin-mcl-radar\scripts\update_all.py\" --push" /sc weekly /d MON,TUE,WED,THU,FRI /st 15:35
```

（要删掉就 `schtasks /delete /tn "宽度雷达" /f`。注意电脑得在那个时间开着。）

**部署到 GitHub Pages 时**，推送不用本机跑：在仓库
`Settings → Secrets and variables → Actions` 里加一个 `PUSH_TOKEN` 密钥
（可选再加一个变量 `PAGE_URL` = 你的页面地址），每个交易日的 Actions
跑完数据后就会自动推送；没配就自动跳过。

---

## 3. 目录结构

```
trin-mcl-radar/
├─ index.html              页面
├─ static/style.css        暗色主题样式
├─ static/app.js           渲染 + ECharts 图表
├─ vendor/echarts.min.js   图表库（本地，不依赖 CDN）
├─ data/history.js         页面数据（自动生成）
├─ data/sectors.js         板块资金流数据（自动生成）
├─ data/pcr.js             期权 PCR 数据（自动生成）
├─ data/flow.js            资金分层数据（自动生成）
├─ data/seats.js           席位持仓数据（自动生成）
├─ data/breadth.csv        每日涨跌家数原始表（自动生成）
├─ scripts/core.py         抓取 + 汇总 + 指标计算
├─ scripts/build_history.py  全量回补历史（慢）
├─ scripts/build_sectors.py  板块资金流（约 10 秒）
├─ scripts/build_pcr.py      期权 PCR（约 1 分钟）
├─ scripts/build_flow.py     资金分层（约 20 秒）
├─ scripts/build_seats.py    席位持仓（约 3 分钟）
├─ scripts/daily_update.py   每日快照更新（快，约 5 秒）
├─ scripts/serve.py          本地服务器 + 刷新接口
└─ .github/workflows/daily.yml  定时任务
```

---

## 4. 常见问题

**Q：为什么和别的软件数字对不上？**
样本口径不同：是否含北交所、是否含 ST、停牌股怎么算、用成交额还是成交量。本工具口径为
「沪深京 A 股（含 ST，剔除停牌），TRIN 用成交额」，与常见的「阿姆氏指数」一致。

**Q：某天数据缺失？**
当天全市场停牌或接口异常导致样本过少时，该日会被过滤（要求上涨+下跌 ≥ 100 家）。
重跑 `python scripts/daily_update.py` 即可补上当天。

**Q：能在微信公众号 / 小程序里用吗？**
不建议。这是纯静态网页，直接浏览器打开即可。

**Q：数据准确吗？**
来自东方财富公开接口，为收盘快照；涨停/跌停是按涨跌幅限制推算的近似值。
仅供个人研究参考，**不构成任何投资建议**。
