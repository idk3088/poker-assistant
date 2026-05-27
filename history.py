"""
对局历史记录 — 追加写入 hand_history.csv
"""
import csv
import os
from datetime import datetime

CSV_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'hand_history.csv')

COLUMNS = [
    'timestamp',
    'my_hand',         # 我的手牌，如 "As Kd"
    'flop',            # 翻牌3张，如 "Qs Js Ts"
    'turn',            # 转牌1张
    'river',           # 河牌1张
    'position',        # 我的位置：BTN / SB / BB / CO / MP / UTG
    'my_action',       # 我的最终动作
    'opponent_actions',# 对手动作序列，用 "|" 分隔
    'pot_size',        # 最终底池总额
    'result',          # 结果：赢 / 输 / 平
]


def record_hand(
    my_hand: str,
    flop: str = '',
    turn: str = '',
    river: str = '',
    position: str = 'BTN',
    my_action: str = '',
    opponent_actions: str = '',
    pot_size: float = 0,
    result: str = '',
) -> None:
    """
    追加一行对局记录到 hand_history.csv。
    文件不存在时自动创建并写入表头。
    """
    row = {
        'timestamp': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'my_hand': my_hand,
        'flop': flop,
        'turn': turn,
        'river': river,
        'position': position,
        'my_action': my_action,
        'opponent_actions': opponent_actions,
        'pot_size': pot_size,
        'result': result,
    }

    file_exists = os.path.exists(CSV_PATH)

    with open(CSV_PATH, 'a', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=COLUMNS)
        if not file_exists:
            writer.writeheader()
        writer.writerow(row)


def read_history() -> list:
    """读取全部对局记录，返回字典列表"""
    if not os.path.exists(CSV_PATH):
        return []
    with open(CSV_PATH, 'r', encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


if __name__ == '__main__':
    # 简单测试：写入一条模拟记录
    record_hand(
        my_hand='As Kd',
        flop='Qs Js Ts',
        turn='2h',
        river='7c',
        position='BTN',
        my_action='加注半池',
        opponent_actions='翻牌前跟注 | 翻牌圈跟注 | 转牌圈弃牌',
        pot_size=150,
        result='赢',
    )
    print(f"记录已写入 → {CSV_PATH}")
    for row in read_history():
        print(row)
