"""
德州扑克核心引擎 — 卡片系统 / 牌型评估 / 手牌范围 / EV 计算
"""
import numpy as np
from itertools import combinations
from collections import Counter

# ============================================================
# 常量
# ============================================================
RANK_CHARS = '23456789TJQKA'   # 点数：2=0, A=12
SUIT_CHARS = 'shdc'            # 花色：s=黑桃, h=红桃, d=方片, c=梅花
SUIT_UNICODE = {'s': '♠', 'h': '♥', 'd': '♦', 'c': '♣'}

# ============================================================
# 卡片系统
# ============================================================
def parse_card(s: str) -> int:
    """
    解析单张牌字符串为 0-51 整数。
    例: "As" → 48 (rank=12=A, suit=0=黑桃)
    """
    if len(s) != 2:
        raise ValueError(f"无效的牌格式: {s}")
    rank_char, suit_char = s[0].upper(), s[1].lower()
    if rank_char not in RANK_CHARS:
        raise ValueError(f"无效点数: {rank_char}")
    if suit_char not in SUIT_CHARS:
        raise ValueError(f"无效花色: {suit_char}")
    rank = RANK_CHARS.index(rank_char)
    suit = SUIT_CHARS.index(suit_char)
    return rank * 4 + suit


def card_to_str(c: int) -> str:
    """将 0-51 整数转为牌字符串，如 48 → 'As'"""
    rank = c // 4
    suit = c % 4
    return f"{RANK_CHARS[rank]}{SUIT_CHARS[suit]}"


def card_to_display(c: int) -> str:
    """转为带花色符号的显示字符串，如 'A♠'"""
    rank = c // 4
    suit = c % 4
    return f"{RANK_CHARS[rank]}{SUIT_UNICODE[SUIT_CHARS[suit]]}"


def parse_hand(s: str) -> tuple:
    """
    解析两手牌字符串。
    例: "As Kd" → (48, 26)
    """
    parts = s.strip().split()
    if len(parts) != 2:
        raise ValueError(f"无效的手牌格式: {s}")
    c1, c2 = parse_card(parts[0]), parse_card(parts[1])
    return (min(c1, c2), max(c1, c2))


def hand_to_str(hand: tuple) -> str:
    """将手牌元组转为字符串，如 (26, 48) → 'Kd As'"""
    return f"{card_to_str(hand[0])} {card_to_str(hand[1])}"


# ============================================================
# 牌型评估器
# ============================================================
def _rank_char_to_int(c: str) -> int:
    """点数字符 → 0-12 整数"""
    return RANK_CHARS.index(c.upper())


def _int_to_rank_char(i: int) -> str:
    """0-12 整数 → 点数字符"""
    return RANK_CHARS[i]


def _check_straight(ranks_sorted_asc: list) -> tuple:
    """
    检查5张牌是否构成顺子。ranks 已升序排列。
    返回: (is_straight, high_rank)
    """
    ranks = ranks_sorted_asc
    if len(ranks) < 5:
        return False, 0
    # 普通顺子：相邻差为1
    is_normal = all(ranks[i + 1] == ranks[i] + 1 for i in range(4))
    if is_normal:
        return True, ranks[-1]
    # 轮子顺子：A-2-3-4-5 → ranks = [0,1,2,3,12]
    if ranks == [0, 1, 2, 3, 12]:
        return True, 3  # 5 为最大牌
    return False, 0


def _encode_score(hand_type: int, kickers: list) -> int:
    """
    将牌型编码为可比较的整数分值。
    hand_type: 0-9 (高牌 → 皇家同花顺)
    kickers: 用于同类型内比较的排序列表
    """
    score = hand_type
    for k in kickers:
        score = score * 13 + k
    # 补齐到5个kicker
    for _ in range(5 - len(kickers)):
        score = score * 13
    return score


def evaluate_5_cards(cards: list) -> int:
    """
    评估5张牌的牌型，返回可比较的整数分值。
    分值越高牌力越强。
    """
    ranks = sorted([c // 4 for c in cards])
    suits = [c % 4 for c in cards]

    is_flush = len(set(suits)) == 1
    is_straight, straight_high = _check_straight(ranks)

    # 频率统计: {rank: count}
    freq = Counter(ranks)
    # 按 (出现次数降序, 点数降序) 排序
    by_freq = sorted(freq.items(), key=lambda x: (x[1], x[0]), reverse=True)

    # --- 按牌型分类 ---
    if is_flush and is_straight:
        if straight_high == 12:  # A-high 同花顺 = 皇家同花顺
            return _encode_score(9, [12])
        return _encode_score(8, [straight_high])

    if by_freq[0][1] == 4:  # 四条
        quad_rank = by_freq[0][0]
        kicker = by_freq[1][0]
        return _encode_score(7, [quad_rank, kicker])

    if by_freq[0][1] == 3 and by_freq[1][1] == 2:  # 葫芦
        trips_rank = by_freq[0][0]
        pair_rank = by_freq[1][0]
        return _encode_score(6, [trips_rank, pair_rank])

    if is_flush:  # 同花
        return _encode_score(5, list(reversed(ranks)))

    if is_straight:  # 顺子
        return _encode_score(4, [straight_high])

    if by_freq[0][1] == 3:  # 三条
        trips_rank = by_freq[0][0]
        kickers = sorted([r for r in ranks if r != trips_rank], reverse=True)
        return _encode_score(3, [trips_rank] + kickers)

    if by_freq[0][1] == 2 and by_freq[1][1] == 2:  # 两对
        hi_pair = max(by_freq[0][0], by_freq[1][0])
        lo_pair = min(by_freq[0][0], by_freq[1][0])
        kicker = by_freq[2][0]
        return _encode_score(2, [hi_pair, lo_pair, kicker])

    if by_freq[0][1] == 2:  # 一对
        pair_rank = by_freq[0][0]
        kickers = sorted([r for r in ranks if r != pair_rank], reverse=True)
        return _encode_score(1, [pair_rank] + kickers)

    # 高牌
    return _encode_score(0, list(reversed(ranks)))


def best_5_from_7(cards: list) -> int:
    """
    从7张牌中选取最佳5张组合，返回最高分值。
    cards: 最多7张牌的整数列表
    """
    if len(cards) < 5:
        # 不足5张：直接评估（Monte Carlo 场景不应该出现）
        return evaluate_5_cards(cards)
    if len(cards) == 5:
        return evaluate_5_cards(cards)
    # C(7,5) = 21 种组合，取最优
    best = -1
    for combo in combinations(cards, 5):
        score = evaluate_5_cards(list(combo))
        if score > best:
            best = score
    return best


def hand_type_name(score: int) -> str:
    """从分值提取牌型名称"""
    t = score
    for _ in range(5):
        t //= 13
    names = ['高牌', '一对', '两对', '三条', '顺子', '同花', '葫芦', '四条', '同花顺', '皇家同花顺']
    return names[t] if t < len(names) else '未知'


# ============================================================
# 手牌范围系统
# ============================================================
def _parse_single_expr(expr: str) -> list:
    """
    解析单个范围表达式，返回 [(r1, r2, suited), ...] 列表。
    r1 >= r2；suited: True=同花, False=非同花, None=对子
    """
    expr = expr.strip()

    # 对子表达式: "AA", "22+", "22-99"
    if len(expr) >= 2 and expr[0] == expr[1]:
        r = _rank_char_to_int(expr[0])
        if len(expr) == 2:
            return [(r, r, None)]
        if expr[2] == '+':
            return [(rr, rr, None) for rr in range(r, 13)]
        if expr[2] == '-' and len(expr) >= 5:
            r_end = _rank_char_to_int(expr[3])
            return [(rr, rr, None) for rr in range(r, r_end + 1)]

    # 同花/非同花表达式: "AKs", "AKo", "A2s+", "K9s+", "A2s-A9s"
    if len(expr) >= 3:
        r1 = _rank_char_to_int(expr[0])
        r2 = _rank_char_to_int(expr[1])
        s_char = expr[2]
        if s_char not in ('s', 'o'):
            raise ValueError(f"无效表达式（缺少 s/o 标识）: {expr}")
        suited = (s_char == 's')

        if len(expr) == 3:
            return [(r1, r2, suited)]

        if len(expr) >= 4 and expr[3] == '+':
            # "A2s+": r2 从当前值到 r1-1
            return [(r1, rr, suited) for rr in range(r2, r1)]

        if len(expr) >= 7 and expr[3] == '-':
            # "A2s-A9s": 第二个牌范围
            r3 = _rank_char_to_int(expr[4])
            r4 = _rank_char_to_int(expr[5])
            # r3 应等于 r1（同一张高牌），r4 为第二张牌上限
            return [(r1, rr, suited) for rr in range(r2, r4 + 1)]

    raise ValueError(f"无法解析范围表达式: {expr}")


def expand_range(exprs: list) -> list:
    """
    将范围表达式列表展开为具体手牌组合。
    返回: [(c1, c2), ...] 列表，c1 < c2
    """
    hands: set = set()

    for expr in exprs:
        parsed = _parse_single_expr(expr)
        for r1, r2, suited in parsed:
            if suited is None:
                # 对子：C(4,2) = 6 种组合
                cards = [r1 * 4 + s for s in range(4)]
                for c1, c2 in combinations(cards, 2):
                    hands.add((min(c1, c2), max(c1, c2)))
            elif suited:
                # 同花：4 种组合（每种花色一个）
                for s in range(4):
                    c1 = r1 * 4 + s
                    c2 = r2 * 4 + s
                    hands.add((min(c1, c2), max(c1, c2)))
            else:
                # 非同花：所有不同花色组合
                for s1 in range(4):
                    for s2 in range(4):
                        if s1 != s2:
                            c1 = r1 * 4 + s1
                            c2 = r2 * 4 + s2
                            hands.add((min(c1, c2), max(c1, c2)))

    return sorted(hands)


# --- 动作 → 范围映射表（硬编码） ---
ACTION_RANGE_MAP = {
    '加注3BB以上': {
        'exprs': ['AA', 'KK', 'QQ', 'AKs', 'AKo'],
        'desc': '强牌范围（AA、KK、QQ、AKs、AKo）',
    },
    '加注1-2BB': {
        'exprs': ['22+', 'A2s+', 'K9s+', 'Q9s+', 'J9s+', 'T9s'],
        'desc': '较宽范围（所有对子+、A同花+、K9s+、Q9s+ 等）',
    },
    '跟注': {
        'exprs': [
            '22-99', 'A2s-A9s', 'K9s+', 'Q9s+',
            'J9s+', 'T9s', '98s', '87s',
        ],
        'desc': '中等范围（中小对子、同花连牌、A同花）',
    },
    '全下': {
        'exprs': ['AA', 'KK', 'AKs'],
        'desc': '极强牌范围（AA、KK、AKs），约50%概率含诈唬',
        'bluff_pct': 0.5,
    },
}


def action_to_range(action: str) -> dict:
    """
    根据对手动作返回手牌范围。
    返回: {'hands': [(c1,c2),...], 'desc': str}
    """
    if action not in ACTION_RANGE_MAP:
        raise ValueError(f"未知动作类型: {action}。可选: {list(ACTION_RANGE_MAP.keys())}")

    info = ACTION_RANGE_MAP[action]
    hands = expand_range(info['exprs'])

    # 全下有50%概率为诈唬 → 加入随机手牌（以权重的形式处理，在计算时混合）
    if 'bluff_pct' in info:
        return {
            'hands': hands,
            'desc': info['desc'],
            'bluff_pct': info['bluff_pct'],
        }

    return {'hands': hands, 'desc': info['desc']}


def _expand_random_hands(known_cards: set, n: int, rng: np.random.Generator) -> list:
    """从剩余牌中随机抽取 n 手牌作为随机范围样本"""
    remaining = sorted(set(range(52)) - known_cards)
    hands = []
    for _ in range(n):
        c1, c2 = sorted(rng.choice(remaining, size=2, replace=False).tolist())
        hands.append((c1, c2))
    return hands


# ============================================================
# EV 计算器
# ============================================================
class EquityCalculator:
    """
    德州扑克胜率与期望值计算器。
    使用 Monte Carlo 模拟枚举剩余发牌组合，计算胜率和 EV。
    """

    def __init__(self, n_simulations: int = 5000, random_seed: int = None):
        """
        n_simulations: Monte Carlo 模拟次数（默认5000）
        random_seed: 随机种子（None=不固定，用于复现）
        """
        self.n_sim = n_simulations
        self.rng = np.random.default_rng(random_seed)

    def calculate(
        self,
        my_hand: tuple,
        community: list,
        pot: float,
        to_call: float,
        opponent_action: str = '跟注',
    ) -> dict:
        """
        计算胜率、EV 并给出建议。

        参数:
            my_hand: 我的手牌，如 (26, 48)
            community: 公牌列表，长度 0-5
            pot: 当前底池总额
            to_call: 需要跟注的金额
            opponent_action: 对手动作类型（用于确定范围）

        返回:
            dict: {
                'equity_random': 对随机手牌胜率,
                'equity_conditioned': 对范围内手牌胜率,
                'ev': 期望值,
                'suggestion': 建议动作,
                'range_desc': 对手范围描述,
            }
        """
        # --- 1. 解析对手范围 ---
        range_info = action_to_range(opponent_action)
        opp_hands = range_info['hands']
        range_desc = range_info['desc']
        bluff_pct = range_info.get('bluff_pct', 0.0)

        # 过滤掉与已知牌冲突的对手手牌
        known = set(my_hand) | set(community)
        opp_hands_valid = [(c1, c2) for (c1, c2) in opp_hands
                           if c1 not in known and c2 not in known]

        # --- 2. 计算条件胜率 ---
        equity_conditioned = self._monte_carlo_equity(
            my_hand, community, opp_hands_valid
        )

        # 如果有诈唬概率，混合随机手牌胜率
        if bluff_pct > 0:
            equity_vs_random = self._monte_carlo_equity(
                my_hand, community, opp_hands=None  # None=随机手牌
            )
            equity_conditioned = (1 - bluff_pct) * equity_conditioned + bluff_pct * equity_vs_random

        # --- 3. 计算对随机手牌的胜率（基础胜率） ---
        equity_random = self._monte_carlo_equity(
            my_hand, community, opp_hands=None
        )

        # --- 4. 计算 EV ---
        # EV = equity * pot - (1 - equity) * to_call
        ev = equity_conditioned * pot - (1 - equity_conditioned) * to_call

        # --- 5. 给出建议 ---
        if equity_conditioned > 0.65 and ev > 0:
            suggestion = '超池加注（手牌优势很大）'
        elif equity_conditioned > 0.55 and ev > 0:
            suggestion = '打半池（手牌有一定优势）'
        elif ev > 0:
            suggestion = '跟注（EV为正）'
        else:
            suggestion = '弃牌（EV为负）'

        return {
            'equity_random': round(equity_random * 100, 1),
            'equity_conditioned': round(equity_conditioned * 100, 1),
            'ev': round(ev, 2),
            'suggestion': suggestion,
            'range_desc': range_desc,
        }

    def _monte_carlo_equity(
        self,
        my_hand: tuple,
        community: list,
        opp_hands: list = None,
    ) -> float:
        """
        Monte Carlo 模拟计算胜率。
        opp_hands=None 时表示对手随机手牌。
        """
        known = list(my_hand) + list(community)
        remaining = np.setdiff1d(np.arange(52), known)
        n_community = len(community)
        n_needed = 5 - n_community

        wins = 0
        ties = 0
        valid_sims = 0

        # 对手手牌为空表示随机范围
        random_opp = (opp_hands is None)

        for _ in range(self.n_sim):
            # 从剩余牌中抽取：n_needed 张公牌 + 2 张对手手牌
            n_draw = n_needed + 2
            if n_draw > len(remaining):
                break

            drawn = self.rng.choice(remaining, size=n_draw, replace=False)
            board_cards = drawn[:n_needed].tolist()
            opp_c1, opp_c2 = int(drawn[n_needed]), int(drawn[n_needed + 1])
            opp_c1, opp_c2 = min(opp_c1, opp_c2), max(opp_c1, opp_c2)

            if not random_opp:
                # 检查对手手牌是否在范围内
                if (opp_c1, opp_c2) not in opp_hands:
                    continue

            # 完整的7张牌
            full_community = community + board_cards
            my_score = best_5_from_7(list(my_hand) + full_community)
            opp_score = best_5_from_7([opp_c1, opp_c2] + full_community)

            if my_score > opp_score:
                wins += 1
            elif my_score == opp_score:
                ties += 1
            valid_sims += 1

        if valid_sims == 0:
            return 0.5

        return (wins + 0.5 * ties) / valid_sims


# ============================================================
# 便捷函数
# ============================================================
def quick_evaluate(
    my_hand_str: str,
    community_strs: list,
    pot: float,
    to_call: float,
    opponent_action: str = '跟注',
    n_sim: int = 5000,
) -> dict:
    """
    一行调用完成 EV 计算（处理字符串输入）。
    例: quick_evaluate("As Kd", ["Qs", "Js", "Ts"], 100, 50, "加注3BB以上")
    """
    my_hand = parse_hand(my_hand_str)
    community = [parse_card(s) for s in community_strs if s]
    calc = EquityCalculator(n_simulations=n_sim)
    return calc.calculate(my_hand, community, pot, to_call, opponent_action)


# ============================================================
# 测试
# ============================================================
if __name__ == '__main__':
    print("=" * 60)
    print("德州扑克引擎测试")
    print("=" * 60)

    calc = EquityCalculator(n_simulations=5000, random_seed=42)

    # ---- 测试1: AA vs 随机手牌，翻牌前 ----
    print("\n[测试1] AA vs 随机手牌 (翻牌前)")
    result = calc.calculate(
        my_hand=parse_hand("As Ah"),
        community=[],
        pot=100,
        to_call=10,
        opponent_action='跟注',
    )
    print(f"  对随机胜率:     {result['equity_random']:.1f}%")
    print(f"  条件胜率:       {result['equity_conditioned']:.1f}%")
    print(f"  EV:             {result['ev']:.2f}")
    print(f"  建议:           {result['suggestion']}")
    print(f"  对手范围:       {result['range_desc']}")
    # 预期: AA 翻牌前对随机手牌胜率约 85%

    # ---- 测试2: AKs vs 随机手牌，翻牌前 ----
    print("\n[测试2] AKs vs 随机手牌 (翻牌前)")
    result = calc.calculate(
        my_hand=parse_hand("As Ks"),
        community=[],
        pot=100,
        to_call=10,
        opponent_action='跟注',
    )
    print(f"  对随机胜率:     {result['equity_random']:.1f}%")
    print(f"  EV:             {result['ev']:.2f}")
    # 预期: AKs 翻牌前胜率约 67%

    # ---- 测试3: 翻牌后对强牌范围 ----
    print("\n[测试3] 顶对 vs 对手加注3BB以上 (翻牌后)")
    result = calc.calculate(
        my_hand=parse_hand("As Kd"),
        community=[parse_card(s) for s in ["Ks", "7h", "2c"]],
        pot=200,
        to_call=80,
        opponent_action='加注3BB以上',
    )
    print(f"  对随机胜率:     {result['equity_random']:.1f}%")
    print(f"  条件胜率:       {result['equity_conditioned']:.1f}%")
    print(f"  EV:             {result['ev']:.2f}")
    print(f"  建议:           {result['suggestion']}")
    print(f"  对手范围:       {result['range_desc']}")

    # ---- 测试4: 听牌 vs 全下 ----
    print("\n[测试4] 同花听牌 vs 对手全下 (翻牌后)")
    result = calc.calculate(
        my_hand=parse_hand("Ah Kh"),
        community=[parse_card(s) for s in ["Qh", "Jh", "2c"]],
        pot=500,
        to_call=200,
        opponent_action='全下',
    )
    print(f"  对随机胜率:     {result['equity_random']:.1f}%")
    print(f"  条件胜率:       {result['equity_conditioned']:.1f}%")
    print(f"  EV:             {result['ev']:.2f}")
    print(f"  建议:           {result['suggestion']}")
    print(f"  对手范围:       {result['range_desc']}")

    # ---- 测试5: 范围展开 ----
    print("\n[测试5] 手牌范围展开")
    for action in ACTION_RANGE_MAP:
        info = action_to_range(action)
        print(f"  {action}: {len(info['hands'])} 手 → {info['desc']}")

    print("\n" + "=" * 60)
    print("测试完成！")
    print("=" * 60)
