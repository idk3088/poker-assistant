"""
AI 对战脚本 — 手动模式（人类输入）和自动模式（AI vs AI）
"""
from ai_agents import (
    HeadsUpGame, create_agent, EVHeroAgent,
    hand_to_str, card_to_str,
)
from history import record_hand


def play_manual(opponent_type: str = 'lag', rng_seed: int = None):
    """
    手动模式：你在终端输入决策，与 AI 对战一局。
    """
    opponent = create_agent(opponent_type, rng_seed=rng_seed)
    game = HeadsUpGame(hero=None, opponent=opponent, rng_seed=rng_seed)
    game.deal()

    print("\n" + "=" * 50)
    print(f"  手动对战 — 你的对手: {opponent.name}")
    print("=" * 50)
    print(f"  你的手牌: {hand_to_str(game.hero_hole)}")

    ended_early = False
    for street in ['preflop', 'flop', 'turn', 'river']:
        # 发公牌
        if street == 'flop':
            game.community = [game.deck[4], game.deck[5], game.deck[6]]
        elif street == 'turn':
            game.community = [game.deck[4], game.deck[5], game.deck[6], game.deck[7]]
        elif street == 'river':
            game.community = [game.deck[4], game.deck[5], game.deck[6], game.deck[7], game.deck[8]]

        community_str = ' '.join(card_to_str(c) for c in game.community) if game.community else '(无)'
        print(f"\n--- {street.upper()} ---")
        print(f"  公牌: {community_str}")
        print(f"  底池: {game.pot}")

        # 对手行动
        if street == 'preflop':
            opp_can_check = True
            opp_to_call = 0
        else:
            opp_can_check = True
            opp_to_call = 0

        opp_action, opp_amount = game.opponent.decide(
            hole=game.opp_hole, community=game.community,
            pot=game.pot, to_call=opp_to_call,
            position='OOP', street=street, can_check=opp_can_check,
        )
        print(f"  对手动作: {opp_action} {opp_amount if opp_action == 'raise' else ''}")

        # 英雄决策
        if opp_action == 'fold':
            print("  对手弃牌，你赢了！")
            result = '赢'
            ended_early = True
            break
        elif opp_action in ('check', 'call'):
            hero_choices = ['check' if opp_action == 'check' else 'call', 'raise']
            print(f"  你可以: {hero_choices}")
            choice = input("  你的选择 (check/call/raise): ").strip().lower()
            if choice == 'raise':
                amount = float(input("  加注金额: ").strip())
                game.pot += amount
            elif choice in ('check', 'call'):
                pass
            else:
                print("  无效输入，视为弃牌")
                result = '输'
                ended_early = True
                break
        else:  # 对手加注
            bet_amount = opp_amount
            game.pot += bet_amount
            hero_choices = ['call', 'raise', 'fold']
            print(f"  对手加注 {bet_amount}，你可以: {hero_choices}")
            choice = input("  你的选择 (call/raise/fold): ").strip().lower()
            if choice == 'raise':
                amount = float(input("  加注金额: ").strip())
                game.pot += amount
            elif choice == 'call':
                game.pot += bet_amount
            elif choice == 'fold':
                print("  你弃牌了")
                result = '输'
                ended_early = True
                break
            else:
                print("  无效输入，视为弃牌")
                result = '输'
                ended_early = True
                break

    if not ended_early:
        # 摊牌
        result = game.showdown()
        result_map = {'win': '赢', 'lose': '输', 'tie': '平'}
        result = result_map[result]
        print(f"\n  摊牌!")
        print(f"  你的手牌: {hand_to_str(game.hero_hole)}")
        print(f"  对手手牌: {hand_to_str(game.opp_hole)}")
        print(f"  公牌: {' '.join(card_to_str(c) for c in game.community)}")
        print(f"  结果: {result}")

    # 记录到 CSV
    record_hand(
        my_hand=hand_to_str(game.hero_hole),
        flop=' '.join(card_to_str(c) for c in game.community[:3]) if len(game.community) >= 3 else '',
        turn=card_to_str(game.community[3]) if len(game.community) >= 4 else '',
        river=card_to_str(game.community[4]) if len(game.community) >= 5 else '',
        position='BTN',
        my_action='手动',
        opponent_actions=f'{opponent_type} AI',
        pot_size=game.pot,
        result=result,
    )
    print(f"\n  已记录到 hand_history.csv")


def play_auto(opponent_type: str = 'lag', n_hands: int = 10, rng_seed: int = None):
    """
    自动模式：EV_Hero vs AI，运行 n_hands 局。
    """
    opponent = create_agent(opponent_type, rng_seed=rng_seed)
    hero = EVHeroAgent(rng_seed=rng_seed + 1000 if rng_seed else None)

    print("\n" + "=" * 50)
    print(f"  自动对战 — EV_Hero vs {opponent.name} ({n_hands}局)")
    print("=" * 50)

    wins = 0
    for i in range(n_hands):
        game = HeadsUpGame(hero, opponent, rng_seed=(rng_seed or 0) + i)
        outcome = game.run_hand()

        if outcome['result'] == '赢':
            wins += 1
        status = '✓' if outcome['result'] == '赢' else '✗'
        community_str = ' '.join(outcome['community'][:3]) if outcome['community'] else ''
        print(f"  局{i+1:2d}: {status} {outcome['result']}  "
              f"手牌:{outcome['hero_hand']} "
              f"公牌:{community_str} "
              f"底池:{outcome['pot']}")

        # 记录到 CSV
        record_hand(
            my_hand=outcome['hero_hand'],
            flop=' '.join(outcome['community'][:3]) if len(outcome['community']) >= 3 else '',
            turn=outcome['community'][3] if len(outcome['community']) >= 4 else '',
            river=outcome['community'][4] if len(outcome['community']) >= 5 else '',
            position='BTN',
            my_action='EV自动',
            opponent_actions=f'{opponent_type} AI',
            pot_size=outcome['pot'],
            result=outcome['result'],
        )

    print(f"\n  总战绩: {wins}胜 / {n_hands - wins}负 "
          f"(胜率 {wins/n_hands*100:.1f}%)")


if __name__ == '__main__':
    import sys

    print("选择对战模式：")
    print("  1. 手动 vs AI（单局）")
    print("  2. 自动 EV vs AI（10局）")
    print("  3. 自动 EV vs AI（50局，统计用）")

    try:
        mode = input("\n请输入模式 (1/2/3): ").strip()
    except (EOFError, KeyboardInterrupt):
        mode = '2'

    print("\n选择 AI 类型：")
    print("  1. LAG 松凶")
    print("  2. TightWeak 紧弱")
    print("  3. Random 随机")

    try:
        ai_choice = input("请输入 AI 类型 (1/2/3): ").strip()
    except (EOFError, KeyboardInterrupt):
        ai_choice = '1'

    ai_map = {'1': 'lag', '2': 'tight_weak', '3': 'random'}
    ai_type = ai_map.get(ai_choice, 'lag')

    if mode == '1':
        play_manual(opponent_type=ai_type)
    elif mode == '3':
        play_auto(opponent_type=ai_type, n_hands=50, rng_seed=42)
    else:
        play_auto(opponent_type=ai_type, n_hands=10, rng_seed=42)
