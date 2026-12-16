# Equity Reversal

研究在特定信息冲击和价格下跌条件下，买入股票是否具有显著的正收益概率，以及这种策略能否获得稳定的风险调整后收益。

研究假说：并非所有股票下跌都值得抄底。当下跌主要由短期行业性冲击、市场情绪或流动性冲击引起，且没有实质性破坏公司的长期盈利逻辑时，买入这些遭受超额下跌的股票，可能获得更高的短期收益胜率。

研究美股在回撤后出现反弹的频率、等待时间和未能修复的损失。这里是首批固定股票池和真实日线快照，尚未运行策略回测。

| 组 | 用途 | 标的 | 日线行数 |
|---|---|---|---:|
| A | 用户选定的候选股 | RIOT、RKLB、IONQ、QBTS、RGTI、IREN、APLD、POET、STX、COHR、SOFI、SMCI、PLTR、WULF、ACHR | 18,338 |
| B | 科技股对照 | NVDA、GOOGL、MSFT、META、AMZN、AVGO、AMD、MU、LRCX、TSM | 12,430 |
| C | ETF 基准 | SPY、QQQ、SOXX | 3,729 |

[分组与起始日](config/universe.csv) · [逐股覆盖与 SHA-256](data/coverage.csv) · [快照清单](data/manifest.json) · [加密日线包](data/daily-20261215.zip.aesgcm)

## 读取数据

截至 2026-12-15 美股收盘，窗口始于 2022-01-03。各自可用区间共 34,497 行，28 只标的共同覆盖 2022-08-08 至 2026-12-15，共 1,094 个交易日。每个 CSV 从早到晚排序。选股名单为事后固定，B 组并未经过逐期基本面筛选。结果只适用于该样本，不能代表历史上可投资的全美股股票池。

本仓库公开。为避免公开再分发行情，完整 CSV 已用 AES-256-GCM 加密，密钥单独交付给所有者。请勿提交密钥、个人 ZIP、提取后的行情或 API 凭据。个人包已含解密后的 CSV，可直接使用。也可在 GitHub 克隆目录下用 Python 3.10+ 操作。

```sh
python3 scripts/snapshot.py
python3 -m pip install cryptography
python3 scripts/snapshot.py --key /path/to/equity-reversal-20261215.key
python3 scripts/snapshot.py --verify
```

第一条只检查公开数据包与名单。解密时校验内容再写入 data/local/，已有目录只校验不覆盖。最后一条校验交易日历、每股文件哈希、价格区间、拆股口径和行数。除解密以外仅用标准库。

```python
import csv
from pathlib import Path
with Path("data/local/daily/ACHR.csv").open() as f:
    bars = list(csv.DictReader(f))
print(bars[-1]["date"], float(bars[-1]["close"]))
```

## 数据口径

- 来源为 [Alpaca 美股历史日线](https://docs.alpaca.markets/us/reference/stockbars)，SIP、1Day、美东交易日期、美元。配套使用市场日历与公司行动记录。截止日之后的除权除息不计入。未使用随机模拟数据。
- date、symbol、group 表示交易日、统一标的代码和分组。open、high、low、close 是按快照末日股数口径处理的价格，**只调拆并股**。volume 以同口径股数计。dividend 是拆股调整后的除息日每股现金分红，未自动再投资。计算含息收益时可用 (close_t + dividend_t) / close_{t-1} − 1。分红依赖供应商当前记录，未独立审计全部派息及 ADR 税费。
- raw_open、raw_high、raw_low、raw_close、raw_volume、raw_trade_count、raw_vwap 与 raw_dividend 保留原始单位。split_ratio 是生效日新股数 / 旧股数，无事件为 1。shares_factor 为严格晚于该日的拆股比例连乘，价格除以该值，成交量乘以该值。请勿再次复权。价格最多保留 8 位小数。
- 拆股处理覆盖 AMZN、GOOGL、NVDA、AVGO、SMCI、LRCX 和两次 SOXX。APLD 交易首日的并股只记事件，不重复调整当日价格。QQQ 在 2022-09-19 有两条同额除息记录，按标的、除息日和金额去重。
- QBTS 从 [2022-08-08](https://www.sec.gov/Archives/edgar/data/1907982/000114036124019610/ny20021875x1_pre14a.htm) 开始，RGTI 从 [2022-03-02](https://www.sec.gov/Archives/edgar/data/1838359/000119312522067932/d506107dex994.htm) 开始，已去掉 189 条前身 SPAC 行情。APLD、POET 分别从 2022-04-13、2022-03-14 开始。COHR 沿用收购方 IIVI 的历史，META 沿用 FB 的历史，已与两组旧代码日线逐行比对。
- 各标的自起始日至截止日均逐日对照同源交易日历，无重复、无缺口、无插值。完整性校验不能替代第二报价源验证。历史复权价格适合测相对收益，筛选历史绝对股价时应使用 raw_close。

## 回测约定草案

优先比较 5% 和 10% 止盈、相对买入价下跌 50% 退出及 10 日、21 日和不限期三种持有规则。收盘后才知道的信号最早下一交易日开盘成交。每股开仓占净值 2% 且不重复加仓时，A 组 15 只满额开仓合计 30%，应另报现金占用。期末未卖仓位按市值核算。均线和回撤指标须留足预热交易日，不能将上市前价格填入。
