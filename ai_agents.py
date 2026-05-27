"""
AI 陪练玩家 — 三种策略智能体 + 对战逻辑
"""
import numpy as np
from poker_engine import (
    parse_hand, card_to_str, best_5_from_7,
    EquityCalculator, ACTION_RANGE_MAP, hand_to_str,
)

# ============================================================
# 手牌强度估算（翻牌前用）
# ============================================================
def _preflop_strength(hole: tuple) -> float:
    """
    翻牌前手牌强度 0~1（简化版）。
    对子>A高同花>高牌连张>同花>非同花
    """
    r1, r2 = max(hole[0] // 4, hole[1] // 4), min(hole[0] // 4, hole[1] // 4)
    suited = (hole[0] % 4) == (hole[1] % 4)
    gap = r1 - r2

    if r1 == r2:  # 对子
        return 0.55 + r1 * 0.035  # 22≈0.55, AA≈0.97

    score = r1 * 0.045 + r2 * 0.015  # 高牌权重
    if suited:
        score += 0.04
    if gap <= 1:
        score += 0.05  # 连张加成
    elif gap == 2:
        score += 0.02

    return min(score, 0.95)


def _postflop_strength(hole: tuple, community: list) -> float:
    """
    翻牌后手牌强度 0~1。
    用牌型分值归一化：皇家同花顺≈1.0, 高牌≈0.3
    """
    if len(community) == 0:
        return _preflop_strength(hole)

    cards = list(hole) + list(community)
    if len(cards) < 5:
        return _preflop_strength(hole)

    score = best_5_from_7(cards)
    # 解码牌型等级（见 evaluate_5_cards 编码）
    t = score
    for _ in range(5):
        t //= 13
    # t 是牌型等级 (0-9)
    kickers = score - t * (13 ** 5)
    max_kicker = 12 * (13 ** 4 + 13 ** 3 + 13 ** 2 + 13 + 1)

    # 归一化: 牌型50% + 踢脚50%
    type_score = t / 9.0
    kicker_score = kickers / max(max_kicker, 1)
    return 0.3 + 0.7 * (0.5 * type_score + 0.5 * kicker_score)


# ============================================================
# 基类
# ============================================================
class PokerAgent:
    """AI 玩家基类"""

    def __init__(self, name: str = 'Agent', rng_seed: int = None):
        self.name = name
        self.rng = np.random.default_rng(rng_seed)
        self.epsilon = 0.1  # 随机探索因子

    def decide(
        self,
        hole: tuple,
        community: list,
        pot: float,
        to_call: float,
        position: str,          # 'IP' 有利位置 / 'OOP' 不利位置
        street: str,            # 'preflop' / 'flop' / 'turn' / 'river'
        can_check: bool = True,
    ) -> tuple:
        """
        返回: (动作, 金额)
        动作: 'fold' / 'check' / 'call' / 'raise'
        """
        raise NotImplementedError

    def _random_action(self, can_check: bool, to_call: float, pot: float) -> tuple:
        """epsilon-greedy 随机动作"""
        if can_check:
            actions = ['check', 'raise']
        else:
            actions = ['fold', 'call', 'raise']
        action = self.rng.choice(actions)
        if action == 'raise':
            return ('raise', round(pot * self.rng.uniform(0.3, 1.0)))
        elif action == 'call':
            return ('call', to_call)
        elif action == 'check':
            return ('check', 0)
        else:
            return ('fold', 0)


# ============================================================
# 松凶型 Agent (LAG)
# ============================================================
class LAGAgent(PokerAgent):
    """
    松凶型：前40%手牌入池，高加注频率，~30%诈唬
    """

    def __init__(self, rng_seed: int = None):
        super().__init__('LAG', rng_seed)

    def decide(self, hole, community, pot, to_call, position, street, can_check=True):
        # epsilon 探索
        if self.rng.random() < self.epsilon:
            return self._random_action(can_check, to_call, pot)

        strength = _postflop_strength(hole, community)

        # 翻牌前：40% 范围入池
        if street == 'preflop':
            if strength < 0.5:  # 后60%手牌
                if can_check:
                    return ('check', 0)
                return ('fold', 0)

            # 入池后倾向于加注
            if self.rng.random() < 0.55:  # 55% 加注
                raise_size = round(pot * self.rng.uniform(0.5, 1.5))
                return ('raise', max(raise_size, to_call * 2))
            elif can_check and to_call == 0:
                return ('check', 0)
            return ('call', to_call)

        # 翻牌后
        if strength > 0.75:  # 强牌 → 加注
            raise_size = round(pot * self.rng.uniform(0.6, 1.5))
            return ('raise', max(raise_size, to_call * 2))
        elif strength > 0.55:  # 中等 → 跟注或小加注
            if self.rng.random() < 0.4:
                return ('raise', round(pot * 0.5))
            elif can_check and to_call == 0:
                return ('check', 0)
            return ('call', to_call)
        elif strength > 0.4:  # 弱牌 → 可能诈唬
            if self.rng.random() < 0.3:  # 30% 诈唬
                return ('raise', round(pot * 0.75))
            elif can_check and to_call == 0:
                return ('check', 0)
            elif to_call > pot * 0.5:  # 跟注太贵则弃牌
                return ('fold', 0)
            return ('call', to_call)
        else:  # 极弱 → 大多弃牌
            if self.rng.random() < 0.1:  # 10% 顽固跟注
                if can_check:
                    return ('check', 0)
                return ('call', to_call)
            if can_check:
                return ('check', 0)
            return ('fold', 0)


# ============================================================
# 紧弱型 Agent (TightWeak)
# ============================================================
class TightWeakAgent(PokerAgent):
    """
    紧弱型：前20%手牌入池，多跟注少加注，~5%诈唬
    """

    def __init__(self, rng_seed: int = None):
        super().__init__('TightWeak', rng_seed)

    def decide(self, hole, community, pot, to_call, position, street, can_check=True):
        if self.rng.random() < self.epsilon:
            return self._random_action(can_check, to_call, pot)

        strength = _postflop_strength(hole, community)

        if street == 'preflop':
            if strength < 0.65:  # 只玩前20%
                if can_check:
                    return ('check', 0)
                return ('fold', 0)

            # 入池后多跟注少加注
            if self.rng.random() < 0.2:  # 仅20%加注
                return ('raise', round(pot * 0.5))
            elif can_check and to_call == 0:
                return ('check', 0)
            return ('call', to_call)

        # 翻牌后
        if strength > 0.7:  # 有牌 → 跟注或小加注
            if self.rng.random() < 0.25:
                return ('raise', round(pot * 0.4))
            elif can_check and to_call == 0:
                return ('check', 0)
            return ('call', to_call)
        elif strength > 0.5:  # 中等 → 跟注（便宜时）
            if to_call > pot * 0.3:  # 太贵就弃
                if can_check:
                    return ('check', 0)
                return ('fold', 0)
            if can_check and to_call == 0:
                return ('check', 0)
            return ('call', to_call)
        else:  # 弱牌 → 弃牌
            if self.rng.random() < 0.05:  # 5% 诈唬
                return ('raise', round(pot * 0.5))
            if can_check:
                return ('check', 0)
            return ('fold', 0)


# ============================================================
# 随机型 Agent
# ============================================================
class RandomAgent(PokerAgent):
    """
    随机型：所有合法动作均等概率
    """

    def __init__(self, rng_seed: int = None):
        super().__init__('Random', rng_seed)
        self.epsilon = 1.0  # 始终随机

    def decide(self, hole, community, pot, to_call, position, street, can_check=True):
        return self._random_action(can_check, to_call, pot)


# ============================================================
# 工厂函数
# ============================================================
def create_agent(agent_type: str, rng_seed: int = None) -> PokerAgent:
    """根据类型名创建 Agent"""
    types = {
        'lag': LAGAgent,
        'tight_weak': TightWeakAgent,
        'random': RandomAgent,
    }
    agent_type = agent_type.lower()
    if agent_type not in types:
        raise ValueError(f"未知 Agent 类型: {agent_type}。可选: {list(types.keys())}")
    return types[agent_type](rng_seed=rng_seed)


# ============================================================
# 对战运行器
# ============================================================
class HeadsUpGame:
    """单挑对战模拟器"""

    def __init__(self, hero, opponent: PokerAgent, rng_seed: int = None):
        self.hero = hero   # 可以是 PokerAgent 或 None（手动模式）
        self.opponent = opponent
        self.rng = np.random.default_rng(rng_seed)
        self.equity_calc = EquityCalculator(n_simulations=3000, random_seed=rng_seed)

        # 本局状态
        self.deck = list(range(52))
        self.hero_hole = None
        self.opp_hole = None
        self.community = []
        self.pot = 0
        self.hero_stack = 0
        self.opp_stack = 0
        self.current_bet = 0
        self.hand_log = []  # 本局日志

    def deal(self) -> None:
        """发牌"""
        self.rng.shuffle(self.deck)
        self.hero_hole = (min(self.deck[0], self.deck[1]), max(self.deck[0], self.deck[1]))
        self.opp_hole = (min(self.deck[2], self.deck[3]), max(self.deck[2], self.deck[3]))
        # 公牌用第 4-8 张（发牌后不立即翻）
        self.community = []
        self.pot = 3   # SB=1 + BB=2
        self.hero_stack = 0   # 本局投入累计
        self.opp_stack = 0
        self.hand_log = []

    def play_street(self, street: str) -> bool:
        """
        执行一个下注轮的双方决策。
        返回 True 表示继续，False 表示有人弃牌。
        """
        n_community = {'preflop': 0, 'flop': 3, 'turn': 4, 'river': 5}[street]

        # 发出对应公牌
        if street == 'flop':
            self.community = [self.deck[4], self.deck[5], self.deck[6]]
        elif street == 'turn':
            self.community = [self.deck[4], self.deck[5], self.deck[6], self.deck[7]]
        elif street == 'river':
            self.community = [self.deck[4], self.deck[5], self.deck[6], self.deck[7], self.deck[8]]

        # --- 对手先行动 (OOP) ---
        if street == 'preflop':
            # 翻牌前：对手放盲注（已在 pot 中），对手决定
            to_call_opp = 1  # 对手在 BB，已经放了2，我们raise的话...
            # 简化：对手直接做决策
            opp_can_check = True
            opp_to_call = 0
        else:
            opp_can_check = True
            opp_to_call = 0

        opp_action, opp_amount = self.opponent.decide(
            hole=self.opp_hole,
            community=self.community,
            pot=self.pot,
            to_call=opp_to_call,
            position='OOP',
            street=street,
            can_check=opp_can_check,
        )

        self.hand_log.append(f"[{street}] 对手({self.opponent.name}): {opp_action} {opp_amount}")

        # --- 英雄回应 ---
        if opp_action == 'fold':
            self.hand_log.append('对手弃牌，英雄获胜')
            return False
        elif opp_action == 'check':
            # 英雄可以 check 或 bet
            hero_to_call = 0
            hero_can_check = True
        elif opp_action == 'call':
            hero_to_call = 0
            hero_can_check = True
        elif opp_action == 'raise':
            hero_to_call = opp_amount
            hero_can_check = False
            self.pot += opp_amount
        else:
            hero_to_call = 0
            hero_can_check = True

        if self.hero is None:
            # 手动模式：由外部调用者处理
            return True

        hero_action, hero_amount = self.hero.decide(
            hole=self.hero_hole,
            community=self.community,
            pot=self.pot,
            to_call=hero_to_call,
            position='IP',
            street=street,
            can_check=hero_can_check,
        )

        self.hand_log.append(f"[{street}] 英雄: {hero_action} {hero_amount}")

        if hero_action == 'fold':
            self.hand_log.append('英雄弃牌，对手获胜')
            return False
        elif hero_action == 'raise':
            self.pot += hero_amount

        self.pot += hero_to_call  # 英雄跟注额
        return True

    def showdown(self) -> str:
        """摊牌：比较双方手牌，返回 'win' / 'lose' / 'tie'"""
        if len(self.community) < 5:
            # 补全公牌（用 Monte Carlo 的方式直接填）
            remaining = [c for c in self.deck
                         if c not in list(self.hero_hole) + list(self.opp_hole) + self.community]
            needed = 5 - len(self.community)
            extra = sorted(self.rng.choice(remaining, size=needed, replace=False).tolist())
            self.community += extra

        hero_score = best_5_from_7(list(self.hero_hole) + self.community)
        opp_score = best_5_from_7(list(self.opp_hole) + self.community)

        if hero_score > opp_score:
            return 'win'
        elif hero_score < opp_score:
            return 'lose'
        return 'tie'

    def run_hand(self) -> dict:
        """运行一整手牌，返回对局总结"""
        self.deal()
        self.hand_log.append(f"英雄: {hand_to_str(self.hero_hole)}")
        self.hand_log.append(f"对手({self.opponent.name}): {hand_to_str(self.opp_hole)}")

        # 四个下注轮
        for street in ['preflop', 'flop', 'turn', 'river']:
            if not self.play_street(street):
                # 有人弃牌
                if '英雄弃牌' in self.hand_log[-1] or '对手获胜' in self.hand_log[-1]:
                    result = 'lose'
                else:
                    result = 'win'
                return {
                    'hero_hand': hand_to_str(self.hero_hole),
                    'opp_hand': hand_to_str(self.opp_hole),
                    'community': [card_to_str(c) for c in self.community],
                    'result': result,
                    'pot': self.pot,
                    'hand_log': self.hand_log,
                    'ended_by': 'fold',
                }

        # 摊牌
        result = self.showdown()
        return {
            'hero_hand': hand_to_str(self.hero_hole),
            'opp_hand': hand_to_str(self.opp_hole),
            'community': [card_to_str(c) for c in self.community],
            'result': {'win': '赢', 'lose': '输', 'tie': '平'}[result],
            'pot': self.pot,
            'hand_log': self.hand_log,
            'ended_by': 'showdown',
        }


# ============================================================
# 自动决策 Agent（用模块一的 EV 计算器）
# ============================================================
class EVHeroAgent(PokerAgent):
    """使用 EV 计算器自动决策的英雄"""

    def __init__(self, rng_seed: int = None):
        super().__init__('EV_Hero', rng_seed)
        self.calc = EquityCalculator(n_simulations=3000, random_seed=rng_seed)

    def decide(self, hole, community, pot, to_call, position, street, can_check=True):
        # 根据对手动作推断范围
        # 简化：视对手为"跟注"范围
        result = self.calc.calculate(
            my_hand=hole,
            community=community,
            pot=pot,
            to_call=max(to_call, 1),
            opponent_action='跟注',
        )

        equity = result['equity_conditioned'] / 100
        ev = result['ev']

        if ev > pot * 0.1:
            return ('raise', round(pot * 0.5))
        elif ev > 0:
            if can_check and to_call == 0:
                return ('check', 0)
            return ('call', to_call)
        else:
            if can_check:
                return ('check', 0)
            return ('fold', 0)


# ============================================================
# 测试
# ============================================================
if __name__ == '__main__':
    print("=" * 60)
    print("AI 陪练测试 — 三种 Agent 各 5 局 vs EV_Hero")
    print("=" * 60)

    for agent_type in ['lag', 'tight_weak', 'random']:
        opponent = create_agent(agent_type, rng_seed=42)
        hero = EVHeroAgent(rng_seed=123)
        print(f"\n--- vs {agent_type.upper()} ---")
        wins = 0
        for i in range(5):
            game = HeadsUpGame(hero, opponent, rng_seed=i * 100)
            result = game.run_hand()
            if result['result'] == '赢':
                wins += 1
            print(f"  局{i+1}: {result['result']} (底池:{result['pot']}) "
                  f"→ {result['hand_log'][-1]}")
        print(f"  总战绩: {wins}胜 / {5-wins}负")
