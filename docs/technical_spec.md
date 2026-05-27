# 德州扑克分析系统 - 技术规范

## 卡片编码系统

### 内部表示
- 每张牌用 0-51 整数表示
- `rank = card // 4`，取值 0-12（0=2, 1=3, ..., 8=T, 9=J, 10=Q, 11=K, 12=A）
- `suit = card % 4`，取值 0-3（0=♠黑桃, 1=♥红桃, 2=♦方片, 3=♣梅花）

### 字符串格式
- 格式：`"{rank}{suit}"`，如 "As"（黑桃A）、"Kd"（方片K）、"Th"（红桃T）
- 解析：`parse_card("As") → 48`（rank=12, suit=0）
- 反向：`card_to_str(48) → "As"`

### 全副牌
- `np.arange(52)` 表示完整 52 张牌
- 已知牌通过 `np.setdiff1d()` 移除

---

## 手牌范围表达式语法

| 表达式 | 含义 | 示例展开 |
|--------|------|---------|
| `22+` | 所有对子 22 到 AA | 22,33,...,AA |
| `AKs` | 同花 AK | AKs |
| `AKo` | 非同花 AK | AKo |
| `A2s+` | A2s 到 AKs | A2s,A3s,...,AKs |
| `22-99` | 22 到 99 | 22,33,...,99 |
| `A2s-A9s` | A2s 到 A9s | A2s,A3s,...,A9s |
| `K9s+` | K9s 到 KQs | K9s,KTs,KJs,KQs（不含 KAs=AKs，避免重复） |

注意：`XXs` 表示同花（两张同花色），`XXo` 表示非同花（两张不同花色）。

---

## 牌型评估算法

### 牌型等级（从高到低）
| 等级 | 名称 | 分值 |
|------|------|------|
| 9 | 皇家同花顺 | — |
| 8 | 同花顺 | — |
| 7 | 四条 | — |
| 6 | 葫芦 | — |
| 5 | 同花 | — |
| 4 | 顺子 | — |
| 3 | 三条 | — |
| 2 | 两对 | — |
| 1 | 一对 | — |
| 0 | 高牌 | — |

### 评分算法
- 输入：5 张牌（整数列表）
- 输出：可比较的整数 score（越大越好）
- 生成 C(7,5)=21 个组合，取最高分
- score 编码：`type * 10^10 + kicker1 * 10^8 + kicker2 * 10^6 + ...`

### 公牌不足时的处理
- 翻牌前（0 张公牌）：Monte Carlo 模拟补全 5 张公牌
- 翻牌（3 张公牌）：Monte Carlo 模拟补全 2 张
- 转牌（4 张公牌）：Monte Carlo 模拟补全 1 张
- 河牌（5 张公牌）：直接比较

---

## 胜率与 EV 计算

### 枚举策略
- 对手手牌枚举：从已知范围中枚举所有可能的 (c1, c2) 组合
- 剩余公牌：Monte Carlo 随机采样（默认 N=5000）
- 每次模拟：比较我方手牌 vs 对手手牌，在同样剩余公牌下的胜负

### EV 公式
```
EV = equity * (pot + to_call) - to_call
```
其中 `equity = 胜率 + 0.5 * 平局率`

### 建议动作判定
- EV > 0.1 * pot → "打半池/超池"
- EV > 0 → "跟注"
- EV ≤ 0 → "弃牌"

### 建议下注量
- 半池：0.5 * pot
- 超池：1.5 * pot
- 具体下注量参考：牌力越强、对手范围越弱 → 下注越大

---

## API 约定

### 核心函数签名
```python
# 卡片系统
def parse_card(s: str) -> int: ...
def card_to_str(c: int) -> str: ...
def parse_hand(s: str) -> tuple[int, int]: ...
def hand_to_str(hand: tuple[int, int]) -> str: ...

# 牌型评估
def evaluate_hand(hole: tuple[int, int], community: list[int]) -> int: ...
def hand_type_name(score: int) -> str: ...

# 手牌范围
def expand_range(exprs: list[str]) -> list[tuple[int, int]]: ...
def action_to_range(action: str, bet_size: float = 0) -> list[str]: ...

# EV 计算
class EquityCalculator:
    def calculate(self, my_hand, community, pot, to_call, opponent_range) -> dict: ...
    # 返回：{"equity": float, "ev": float, "suggestion": str, "range_desc": str}
```

### 数据类型
- 卡片：int (0-51)
- 手牌：tuple[int, int]
- 公牌：list[int]（长度 0-5）
- 范围：list[tuple[int, int]]

---

## 性能要求
- Monte Carlo 5000 次模拟应在 3 秒内完成
- 使用 numpy 批量生成随机牌
- 使用 itertools.combinations 生成范围组合
- 避免在循环内创建大量 Python 对象
