"""
对局数据分析 — 读取 hand_history.csv，用 pandas 做聚合统计
"""
import os
import pandas as pd

CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hand_history.csv')


def load_data() -> pd.DataFrame:
    """读取对局数据，返回清洗后的 DataFrame"""
    if not os.path.exists(CSV_PATH):
        print(f"错误: 找不到 {CSV_PATH}，请先记录对局。")
        return pd.DataFrame()

    df = pd.read_csv(CSV_PATH, encoding='utf-8-sig')

    # 清洗：确保 pot_size 是数值
    df['pot_size'] = pd.to_numeric(df['pot_size'], errors='coerce').fillna(0)

    # 衍生列：手牌类型
    df['hand_category'] = df['my_hand'].apply(_classify_hand)

    # 衍生列：翻牌圈是否持续下注
    df['cbet_flop'] = df['opponent_actions'].apply(_has_flop_bet)

    # 衍生列：转牌圈是否弃牌
    df['fold_turn'] = df['opponent_actions'].apply(_has_turn_fold)

    # 衍生列：是否开池加注
    df['open_raise'] = df['my_action'].apply(lambda a: '加注' in str(a))

    return df


def _classify_hand(hand_str: str) -> str:
    """
    手牌分类：对子 / 同花连张 / 高牌 / 其他
    """
    if pd.isna(hand_str) or not hand_str:
        return '未知'
    parts = str(hand_str).split()
    if len(parts) != 2:
        return '未知'

    rank_map = {c: i for i, c in enumerate('23456789TJQKA')}
    try:
        r1 = rank_map.get(parts[0][0].upper(), -1)
        r2 = rank_map.get(parts[1][0].upper(), -1)
        suited = parts[0][1].lower() == parts[1][1].lower()
    except (IndexError, AttributeError):
        return '未知'

    if r1 == r2:
        return '对子'
    if suited and abs(r1 - r2) <= 2 and r1 != r2:
        return '同花连张'
    if r1 >= 10 or r2 >= 10:  # A / K / Q / J high
        return '高牌'
    return '其他'


def _has_flop_bet(actions_str: str) -> bool:
    """对手动作序列中是否包含翻牌圈下注或加注"""
    if pd.isna(actions_str):
        return False
    return any(kw in str(actions_str) for kw in ['翻牌圈下注', '翻牌圈加注'])


def _has_turn_fold(actions_str: str) -> bool:
    """对手动作序列中是否包含转牌圈弃牌"""
    if pd.isna(actions_str):
        return False
    return '转牌圈弃牌' in str(actions_str)


def analyze(df: pd.DataFrame) -> None:
    """输出各项统计指标"""
    if df.empty:
        print("没有数据可供分析。")
        return

    print("=" * 60)
    print("德州扑克对局数据分析")
    print("=" * 60)
    print(f"总对局数: {len(df)}")
    print()

    # ---- 1. 各位置开池加注频率 ----
    print("【各位置开池加注频率】")
    pos_stats = df.groupby('position').agg(
        总局数=('open_raise', 'count'),
        开池加注次数=('open_raise', 'sum'),
    )
    pos_stats['开池加注率'] = (pos_stats['开池加注次数'] / pos_stats['总局数'] * 100).round(1)
    pos_stats['开池加注率'] = pos_stats['开池加注率'].astype(str) + '%'
    print(pos_stats.to_string())
    print()

    # ---- 2. 翻牌圈持续下注频率 ----
    print("【翻牌圈持续下注频率】")
    cbet_total = df['cbet_flop'].sum()
    cbet_rate = cbet_total / len(df) * 100 if len(df) > 0 else 0
    print(f"  翻牌圈对手持续下注次数: {int(cbet_total)} / {len(df)}")
    print(f"  持续下注频率: {cbet_rate:.1f}%")
    print()

    # ---- 3. 转牌圈弃牌率 ----
    print("【转牌圈弃牌率】")
    fold_total = df['fold_turn'].sum()
    fold_rate = fold_total / len(df) * 100 if len(df) > 0 else 0
    print(f"  转牌圈对手弃牌次数: {int(fold_total)} / {len(df)}")
    print(f"  弃牌率: {fold_rate:.1f}%")
    print()

    # ---- 4. 不同手牌类型盈亏 ----
    print("【各手牌类型盈亏统计】")
    cat_stats = df.groupby('hand_category').agg(
        局数=('result', 'count'),
        胜场=('result', lambda x: (x == '赢').sum()),
        负场=('result', lambda x: (x == '输').sum()),
        平局=('result', lambda x: (x == '平').sum()),
        平均底池=('pot_size', 'mean'),
    )
    cat_stats['胜率'] = (cat_stats['胜场'] / cat_stats['局数'] * 100).round(1)
    cat_stats['胜率'] = cat_stats['胜率'].astype(str) + '%'
    cat_stats['平均底池'] = cat_stats['平均底池'].round(1)
    print(cat_stats.to_string())
    print()

    # ---- 5. 总体统计 ----
    print("【总体统计】")
    total_wins = (df['result'] == '赢').sum()
    total_losses = (df['result'] == '输').sum()
    total_ties = (df['result'] == '平').sum()
    avg_pot = df['pot_size'].mean()
    print(f"  总胜率: {total_wins / len(df) * 100:.1f}%")
    print(f"  胜 {total_wins} / 负 {total_losses} / 平 {total_ties}")
    print(f"  平均底池: {avg_pot:.1f}")
    print()

    # ---- 6. 各位置胜率 ----
    print("【各位置胜率】")
    pos_win = df.groupby('position').agg(
        总局数=('result', 'count'),
        胜率=('result', lambda x: round((x == '赢').sum() / len(x) * 100, 1)),
    )
    pos_win['胜率'] = pos_win['胜率'].astype(str) + '%'
    print(pos_win.to_string())
    print()

    print("=" * 60)
    print("分析完成！")
    print("=" * 60)


if __name__ == '__main__':
    df = load_data()
    analyze(df)
