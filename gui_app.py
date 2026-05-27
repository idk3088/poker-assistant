"""
德州扑克分析系统 — tkinter 图形界面
首页三模块入口 → 各自独立页面
模块三：多人绿色牌桌
"""
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox, filedialog
import base64, io, json
import numpy as np
from PIL import Image, ImageTk
from poker_engine import (
    parse_hand, parse_card, card_to_str, card_to_display,
    EquityCalculator, ACTION_RANGE_MAP,
)
from ai_agents import create_agent, hand_to_str, best_5_from_7
from history import record_hand, read_history

# ============================================================
# 主题
# ============================================================
BG      = '#E8F1F8'
WHITE   = '#FFFFFF'
CARD_BG = '#F5F8FB'
TEXT    = '#1E2F3F'
HINT    = '#7B93A8'
BLUE    = '#3B7DD8'
GREEN   = '#27AE60'
RED     = '#D64545'
ORANGE  = '#E6842E'
BORDER  = '#D0DDE8'

FELT_BG     = '#1B5E20'   # 深绿牌桌
FELT_LIGHT  = '#2E7D32'
TABLE_BORDER = '#8D6E63'  # 棕色桌边
GOLD        = '#FFD54F'
CHIP_RED    = '#C62828'
CHIP_BLUE   = '#1565C0'

RANKS  = ['A','K','Q','J','T','9','8','7','6','5','4','3','2']
RANK_C = '23456789TJQKA'
SUIT_D = {'s':('♠','#1E2F3F'), 'h':('♥','#D64545'),
          'd':('♦','#D64545'), 'c':('♣','#1E2F3F')}
SUITS  = ['s','h','d','c']
POSITIONS = ['BTN','SB','BB','CO','MP','UTG']


# ============================================================
# 卡片组件
# ============================================================
class CardView(tk.Frame):
    def __init__(self, parent, size='normal'):
        w, h, fz = (72,56,26) if size=='normal' else (56,42,20)
        super().__init__(parent, bg=WHITE, highlightbackground=BORDER,
                         highlightthickness=1, width=w, height=h)
        self.pack_propagate(False)
        self.lbl = tk.Label(self, text='', font=('微软雅黑',fz,'bold'), bg=WHITE, fg=TEXT)
        self.lbl.pack(expand=True)

    def set(self, rank_char, suit_key):
        sym, color = SUIT_D.get(suit_key, ('?',TEXT))
        self.lbl.config(text=f'{rank_char}{sym}', fg=color)

    def clear(self): self.lbl.config(text='', fg=TEXT)


class CardPicker(CardView):
    def __init__(self, parent, label=''):
        w, h, fz = (72,56,26)
        super().__init__(parent)
        # override parent init with our own
        self.pack_propagate(False)
        tk.Frame.__init__(self, parent, bg=CARD_BG, width=w+20, height=h+60)
        self.pack_propagate(False)
        self.view = CardView(self)
        self.view.pack(pady=(6,2))
        tk.Label(self, text=label, font=('微软雅黑',8), bg=CARD_BG, fg=HINT).pack()
        bar = tk.Frame(self, bg=CARD_BG); bar.pack(pady=(1,4))
        self.rv, self.sv = tk.StringVar(), tk.StringVar()
        ttk.Combobox(bar, textvariable=self.rv, values=['']+RANKS, width=4, state='readonly').pack(side=tk.LEFT,padx=1)
        ttk.Combobox(bar, textvariable=self.sv, values=['']+[SUIT_D[k][0] for k in SUITS],
                     width=4, state='readonly').pack(side=tk.LEFT,padx=1)
        self.rv.trace_add('write', self._up)
        self.sv.trace_add('write', self._up)

    def _up(self,*a):
        r=self.rv.get(); sk=self._sk()
        if r and sk: self.view.set(r, sk)
        else: self.view.clear()

    def _sk(self):
        sd=self.sv.get()
        for k in SUITS:
            if SUIT_D[k][0]==sd: return k
        return ''

    def get(self):
        r,s=self.rv.get(),self._sk()
        return f'{r}{s}' if r and s else ''

    def set_card(self,s):
        if len(s)==2:
            self.rv.set(s[0])
            for k in SUITS:
                if k==s[1]: self.sv.set(SUIT_D[k][0]); break

    def clear(self): self.rv.set(''); self.sv.set('')


# ============================================================
# 辅助
# ============================================================
def _back_btn(parent, cmd):
    b = tk.Label(parent, text='← 返回首页', font=('微软雅黑',10), fg=BLUE, bg=BG, cursor='hand2')
    b.bind('<Button-1>',lambda e: cmd())
    b.bind('<Enter>',lambda e: b.config(fg=ORANGE))
    b.bind('<Leave>',lambda e: b.config(fg=BLUE))
    return b

def _btn(parent, text, cmd, color=BLUE, w=14):
    return tk.Button(parent, text=text, command=cmd, font=('微软雅黑',10),
                     bg=color, fg='white', activebackground=color, relief=tk.FLAT,
                     borderwidth=0, padx=14, pady=6, cursor='hand2', width=w)

def _card_display(card_int):
    if card_int is None: return None,None
    return RANK_C[card_int//4], SUITS[card_int%4]


# ============================================================
# 主应用
# ============================================================
class PokerApp:
    def __init__(self, root):
        self.root = root
        self.root.title('德州扑克分析系统')
        self.root.geometry('920x740')
        self.root.minsize(840,660)
        self.root.configure(bg=BG)
        style = ttk.Style(); style.theme_use('clam')
        style.configure('TCombobox', fieldbackground=WHITE, background=WHITE)
        self.body = tk.Frame(root, bg=BG)
        self.body.pack(fill=tk.BOTH, expand=True)
        self.calc = EquityCalculator(n_simulations=5000)
        self._show_menu()

    # ============================================================
    # 导航
    # ============================================================
    def _clear(self):
        for w in self.body.winfo_children(): w.destroy()

    def _page(self, title):
        top = tk.Frame(self.body, bg=BG); top.pack(fill=tk.X, padx=20, pady=(16,0))
        _back_btn(top, self._show_menu).pack(side=tk.LEFT)
        tk.Label(top, text=title, font=('微软雅黑',14,'bold'), bg=BG, fg=TEXT).pack(side=tk.LEFT, padx=(16,0))
        tk.Frame(self.body, bg=BORDER, height=1).pack(fill=tk.X, padx=20, pady=(8,0))
        p = tk.Frame(self.body, bg=BG); p.pack(fill=tk.BOTH, expand=True, padx=20, pady=(12,16))
        return p

    # ============================================================
    # 首页
    # ============================================================
    def _show_menu(self):
        self._clear()
        inner = tk.Frame(self.body, bg=BG); inner.pack(expand=True)
        tk.Label(inner, text='德州扑克分析系统', font=('微软雅黑',22,'bold'), bg=BG, fg=TEXT).pack(pady=(0,4))
        tk.Label(inner, text='GTO决策 · 对局分析 · 多人AI对战', font=('微软雅黑',11), bg=BG, fg=HINT).pack(pady=(0,30))
        row = tk.Frame(inner, bg=BG); row.pack()
        for icon, t, d, cmd in [
            ('📊','EV与GTO决策','输入手牌公牌信息\n计算胜率EV底池赔率\n给GTO建议',self._show_m1),
            ('📋','对局分析','查看历史对局记录\n各位置手牌类型统计\n胜率盈亏数据分析',self._show_m2),
            ('🤖','多人AI对战','绿色牌桌真实体验\n2-10人同桌竞技\n每步EV建议辅助',self._show_m3),
        ]:
            c = tk.Frame(row, bg=WHITE, highlightbackground=BORDER, highlightthickness=1, padx=20, pady=16)
            c.pack(side=tk.LEFT, padx=12)
            tk.Label(c, text=icon, font=('微软雅黑',36), bg=WHITE).pack(pady=(0,6))
            tk.Label(c, text=t, font=('微软雅黑',13,'bold'), bg=WHITE, fg=TEXT).pack()
            tk.Label(c, text=d, font=('微软雅黑',9), bg=WHITE, fg=HINT, justify=tk.CENTER).pack(pady=(6,10))
            tk.Button(c, text='进入模块', command=cmd, font=('微软雅黑',10),
                      bg=BLUE, fg='white', activebackground=BLUE, relief=tk.FLAT,
                      padx=16, pady=5, cursor='hand2').pack()
        tk.Label(self.body, text='数据: hand_history.csv  |  终端: python analyze.py',
                 font=('微软雅黑',8), bg=BG, fg=HINT).pack(side=tk.BOTTOM, pady=10)

    # ============================================================
    # 模块一：EV与GTO决策
    # ============================================================
    def _show_m1(self):
        self._clear(); page = self._page('模块一：EV与GTO决策')
        top = tk.Frame(page, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
        top.pack(fill=tk.X)

        # ---- 截图识别区域 ----
        ss_head = tk.Frame(top, bg=ORANGE); ss_head.pack(fill=tk.X)
        tk.Label(ss_head, text='📸  截图识别 (豆包API)  |  识别后自动填入下方选牌器', font=('微软雅黑',9,'bold'),
                bg=ORANGE, fg='white').pack(side=tk.LEFT, padx=14, pady=6)
        self.m1_ss_label = tk.Label(ss_head, text='', font=('微软雅黑',8), bg=ORANGE, fg='white')
        self.m1_ss_label.pack(side=tk.LEFT, padx=4)

        ss_row = tk.Frame(top, bg=CARD_BG); ss_row.pack(fill=tk.X, padx=14, pady=(6,2))
        tk.Label(ss_row, text='API Key', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT)
        self.m1_api_key = tk.StringVar()
        tk.Entry(ss_row, textvariable=self.m1_api_key, width=28, font=('Consolas',9),
                show='*', relief=tk.SOLID).pack(side=tk.LEFT, padx=(4,10))
        tk.Label(ss_row, text='端点ID', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT)
        self.m1_vmodel = tk.StringVar(value='ep-')
        tk.Entry(ss_row, textvariable=self.m1_vmodel, width=22, font=('Consolas',9),
                relief=tk.SOLID).pack(side=tk.LEFT, padx=(4,12))
        _btn(ss_row, '选择截图', self._m1_select_image, BLUE, 11).pack(side=tk.LEFT, padx=(0,8))
        _btn(ss_row, '识别牌面', self._m1_recognize, GREEN, 11).pack(side=tk.LEFT)

        # 提示
        hint_row = tk.Frame(top, bg=CARD_BG); hint_row.pack(fill=tk.X, padx=14, pady=(0,4))
        tk.Label(hint_row, text='豆包API → 火山引擎Ark控制台 → 创建推理端点 → 复制端点ID（格式: ep-xxxxx）',
                font=('微软雅黑',8), bg=CARD_BG, fg=HINT).pack(anchor='w')

        # 截图预览
        self.m1_preview = tk.Label(top, text='尚未选择截图', font=('微软雅黑',8), bg=CARD_BG, fg=HINT)
        self.m1_preview.pack(anchor='w', padx=14, pady=(2,6))
        self.m1_image_path = None

        # ---- 手牌输入 ----
        tk.Label(top, text='我的手牌', font=('微软雅黑',10,'bold'), bg=CARD_BG, fg=TEXT).pack(anchor='w', padx=14, pady=(4,0))
        hr = tk.Frame(top, bg=CARD_BG); hr.pack(fill=tk.X, padx=14, pady=(2,8))
        self.m1_h1 = CardPicker(hr,'手牌1'); self.m1_h1.pack(side=tk.LEFT, padx=(0,12))
        self.m1_h2 = CardPicker(hr,'手牌2'); self.m1_h2.pack(side=tk.LEFT)

        tk.Label(top, text='公牌（留空=未发出）', font=('微软雅黑',10,'bold'), bg=CARD_BG, fg=TEXT).pack(anchor='w', padx=14)
        cr = tk.Frame(top, bg=CARD_BG); cr.pack(fill=tk.X, padx=14, pady=(2,8))
        self.m1_comm = []; [self.m1_comm.append(CardPicker(cr, f'公牌{i+1}')) or self.m1_comm[-1].pack(side=tk.LEFT, padx=5) for i in range(5)]

        pr = tk.Frame(top, bg=CARD_BG); pr.pack(fill=tk.X, padx=14, pady=(2,10))
        tk.Label(pr, text='对手动作', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT, padx=(0,2))
        self.m1_act = tk.StringVar(value='跟注')
        ttk.Combobox(pr, textvariable=self.m1_act, values=list(ACTION_RANGE_MAP.keys()), width=14, state='readonly').pack(side=tk.LEFT, padx=(0,16))
        tk.Label(pr, text='底池', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT, padx=(0,2))
        self.m1_pot = tk.StringVar(value='100'); tk.Entry(pr, textvariable=self.m1_pot, width=7, font=('微软雅黑',10), relief=tk.SOLID).pack(side=tk.LEFT, padx=(0,16))
        tk.Label(pr, text='跟注', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT, padx=(0,2))
        self.m1_call = tk.StringVar(value='10'); tk.Entry(pr, textvariable=self.m1_call, width=7, font=('微软雅黑',10), relief=tk.SOLID).pack(side=tk.LEFT, padx=(0,16))
        tk.Label(pr, text='位置', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT, padx=(0,2))
        self.m1_pos = tk.StringVar(value='BTN'); ttk.Combobox(pr, textvariable=self.m1_pos, values=POSITIONS, width=5, state='readonly').pack(side=tk.LEFT)
        _btn(top, '计算胜率与EV', self._m1_calc, BLUE).pack(pady=(6,12))

        rf = tk.Frame(page, bg=WHITE, highlightbackground=BORDER, highlightthickness=1); rf.pack(fill=tk.BOTH, expand=True, pady=(10,0))
        tk.Label(rf, text='计算结果', font=('微软雅黑',10,'bold'), bg=WHITE, fg=TEXT).pack(anchor='w', padx=16, pady=(12,6))
        g = tk.Frame(rf, bg=WHITE); g.pack(fill=tk.X, padx=16)
        self.m1_lbl = {}
        for r,(c0,c1) in enumerate([('随机胜率','条件胜率'),('期望值EV','底池赔率'),('GTO建议','')]):
            tk.Label(g, text=c0, font=('微软雅黑',9), bg=WHITE, fg=HINT, width=10, anchor='w').grid(row=r, column=0, sticky='w', pady=4)
            self.m1_lbl[c0] = tk.Label(g, text='—', font=('微软雅黑',12,'bold'), bg=WHITE, fg=TEXT)
            self.m1_lbl[c0].grid(row=r, column=1, sticky='w', pady=4)
            if c1:
                tk.Label(g, text=c1, font=('微软雅黑',9), bg=WHITE, fg=HINT, width=10, anchor='w').grid(row=r, column=2, sticky='w', pady=4, padx=(30,0))
                self.m1_lbl[c1] = tk.Label(g, text='—', font=('微软雅黑',12,'bold'), bg=WHITE, fg=TEXT)
                self.m1_lbl[c1].grid(row=r, column=3, sticky='w', pady=4)
            else:
                self.m1_lbl[c0].grid(row=r, column=1, columnspan=3, sticky='w', pady=4)
        tk.Frame(rf, bg=BORDER, height=1).pack(fill=tk.X, padx=16, pady=4)
        self.m1_hint = tk.Label(rf, text='GTO法则：底池赔率 = 跟注÷(底池+跟注)。胜率>赔率→跟注+GTO',
                                font=('微软雅黑',8), bg=WHITE, fg=HINT, wraplength=760, justify='left')
        self.m1_hint.pack(anchor='w', padx=16, pady=(0,10))

    def _m1_select_image(self):
        path = filedialog.askopenfilename(
            title='选择扑克牌桌截图',
            filetypes=[('图片文件','*.png *.jpg *.jpeg *.bmp'),('全部文件','*.*')],
        )
        if path:
            self.m1_image_path = path
            name = path.split('/')[-1]
            if len(name) > 50: name = '...' + name[-47:]
            self.m1_preview.config(text=f'📎 {name}', fg=TEXT)
            # 显示缩略图
            try:
                img = Image.open(path)
                img.thumbnail((120, 80), Image.LANCZOS)
                self.m1_thumb = ImageTk.PhotoImage(img)
                self.m1_preview.config(image=self.m1_thumb, compound='left', text='')
            except Exception:
                pass
            self.m1_ss_label.config(text='已加载', fg='white')

    def _m1_recognize(self):
        if not self.m1_image_path:
            self.m1_ss_label.config(text='请先选择截图', fg='white')
            return

        api_key = self.m1_api_key.get().strip()
        if not api_key:
            self.m1_ss_label.config(text='请输入豆包API Key', fg='white')
            return

        self.m1_ss_label.config(text='识别中...', fg='white')
        self.root.update_idletasks()

        try:
            cards = self._call_doubao_vision(api_key)
            # 填入选牌器
            hand = cards.get('hand', [])
            if len(hand) >= 2:
                self.m1_h1.set_card(hand[0])
                self.m1_h2.set_card(hand[1])
            community = cards.get('community', [])
            for i, cp in enumerate(self.m1_comm[:5]):
                if i < len(community):
                    cp.set_card(community[i])
                else:
                    cp.clear()
            self.m1_ss_label.config(text='识别完成 ✓', fg='white')
        except Exception as e:
            self.m1_ss_label.config(text=f'失败: {e}', fg='white')

    def _call_doubao_vision(self, api_key: str) -> dict:
        import urllib.request, urllib.error

        # 读取图片，压缩到合理大小再 base64
        img = Image.open(self.m1_image_path)
        w, h = img.size
        max_dim = 1280
        if max(w, h) > max_dim:
            ratio = max_dim / max(w, h)
            img = img.resize((int(w * ratio), int(h * ratio)), Image.LANCZOS)

        buf = io.BytesIO()
        img.convert('RGB').save(buf, format='JPEG', quality=75)
        img_data = base64.b64encode(buf.getvalue()).decode('utf-8')
        mime = 'image/jpeg'

        prompt = """请识别这张德州扑克牌桌截图中的所有扑克牌。返回严格的JSON格式（不要markdown代码块）：

{
  "hand": ["As", "Kd"],
  "community": ["Qh", "Js", "Ts", "2c", "5h"]
}

规则：
- hand: 我的手牌（2张），如果没有手牌或看不清返回空数组
- community: 公牌（0-5张），按从左到右顺序
- 每张牌格式: 点数(A/K/Q/J/T/9/8/7/6/5/4/3/2) + 花色(s=黑桃♠/h=红桃♥/d=方片♦/c=梅花♣)
- 只返回JSON，不要任何解释"""

        data = json.dumps({
            'model': self.m1_vmodel.get().strip(),
            'messages': [
                {'role': 'user', 'content': [
                    {'type': 'text', 'text': prompt},
                    {'type': 'image_url', 'image_url': {'url': f'data:{mime};base64,{img_data}'}},
                ]},
            ],
            'temperature': 0.1,
            'max_tokens': 300,
        }).encode('utf-8')

        url = 'https://ark.cn-beijing.volces.com/api/v3/chat/completions'

        req = urllib.request.Request(
            url,
            data=data,
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {api_key}',
            },
        )

        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                result = json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            body = e.read().decode('utf-8', errors='replace')
            raise Exception(f'HTTP {e.code}: {body[:200]}') from e

        if 'choices' not in result:
            raise Exception(f'API返回异常: {json.dumps(result, ensure_ascii=False)[:300]}')

        content = result['choices'][0]['message']['content'].strip()

        # 解析 JSON（处理可能的 markdown 代码块）
        if '```' in content:
            content = content.split('```')[1]
            if content.startswith('json'):
                content = content[4:]
        return json.loads(content)

    def _m1_calc(self):
        c1, c2 = self.m1_h1.get(), self.m1_h2.get()
        if not c1 or not c2: return messagebox.showwarning('输入有误','请选择两张手牌')
        if c1 == c2: return messagebox.showwarning('输入有误','两张手牌不能相同')
        try: hand = parse_hand(f'{c1} {c2}')
        except Exception as e: return messagebox.showwarning('输入有误',str(e))
        cs = []; ci = []
        for i,cp in enumerate(self.m1_comm):
            s=cp.get()
            if s:
                if s in cs: return messagebox.showwarning('输入有误',f'公牌{i+1}重复')
                if s in (c1,c2): return messagebox.showwarning('输入有误',f'公牌{i+1}与手牌冲突')
                cs.append(s); ci.append(parse_card(s))
        try: pot, tc = float(self.m1_pot.get()), float(self.m1_call.get())
        except ValueError: return messagebox.showwarning('输入有误','底池和跟注必须为数字')
        r = self.calc.calculate(hand, ci, pot, tc, self.m1_act.get())
        po = tc/(pot+tc)*100 if (pot+tc)>0 else 0
        self.m1_lbl['随机胜率'].config(text=f'{r["equity_random"]}%')
        self.m1_lbl['条件胜率'].config(text=f'{r["equity_conditioned"]}%')
        ev = r['ev']; self.m1_lbl['期望值EV'].config(text=f'{ev:+.2f}', fg=GREEN if ev>0 else RED)
        self.m1_lbl['底池赔率'].config(text=f'{po:.1f}%')
        s = r['suggestion']
        self.m1_lbl['GTO建议'].config(text=s, fg=GREEN if '加注' in s else (BLUE if '跟注' in s else RED))

    # ============================================================
    # 模块二：对局分析 + AI教练
    # ============================================================
    def _show_m2(self):
        self._clear(); page = self._page('模块二：对局分析')

        # --- 统计区 ---
        bar = tk.Frame(page, bg=BG); bar.pack(fill=tk.X, pady=(0,4))
        _btn(bar, '刷新数据', self._m2_refresh, BLUE, 12).pack(side=tk.LEFT)
        self.m2_txt = scrolledtext.ScrolledText(page, font=('Consolas',10), bg='#FAFBFC',
                                                 fg=TEXT, wrap=tk.WORD, borderwidth=1, relief=tk.SOLID,
                                                 height=14)
        self.m2_txt.pack(fill=tk.X); self._m2_refresh()

        # --- AI教练区 ---
        ai_frame = tk.Frame(page, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
        ai_frame.pack(fill=tk.X, pady=(10,0))

        tk.Label(ai_frame, text='AI 教练 (DeepSeek)', font=('微软雅黑',10,'bold'),
                bg=CARD_BG, fg=TEXT).pack(anchor='w', padx=14, pady=(10,2))

        key_row = tk.Frame(ai_frame, bg=CARD_BG); key_row.pack(fill=tk.X, padx=14, pady=(4,6))
        tk.Label(key_row, text='API Key', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT)
        self.m2_api_key = tk.StringVar()
        tk.Entry(key_row, textvariable=self.m2_api_key, width=40, font=('Consolas',9),
                show='*', relief=tk.SOLID).pack(side=tk.LEFT, padx=(8,12))
        tk.Label(key_row, text='模型', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT)
        self.m2_model = tk.StringVar(value='deepseek-chat')
        ttk.Combobox(key_row, textvariable=self.m2_model, width=16,
                     values=['deepseek-chat','deepseek-reasoner'], state='readonly').pack(side=tk.LEFT, padx=(8,12))
        _btn(key_row, 'AI 教练分析', self._m2_ai_analyze, ORANGE, 13).pack(side=tk.LEFT)

        # 加载进度
        self.m2_ai_status = tk.Label(ai_frame, text='输入 API Key 后点击分析', font=('微软雅黑',9),
                                      bg=CARD_BG, fg=HINT, wraplength=800, justify='left')
        self.m2_ai_status.pack(anchor='w', padx=14, pady=(0,4))

        # AI 回复
        ai_out = tk.Frame(ai_frame, bg=CARD_BG); ai_out.pack(fill=tk.X, padx=14, pady=(0,10))
        self.m2_ai_txt = scrolledtext.ScrolledText(ai_out, font=('微软雅黑',10), bg=WHITE,
                                                     fg=TEXT, wrap=tk.WORD, borderwidth=1, relief=tk.SOLID,
                                                     height=10)
        self.m2_ai_txt.pack(fill=tk.X)

    def _m2_refresh(self):
        from analyze import load_data, analyze as ra
        import io, sys
        old=sys.stdout; sys.stdout=buf=io.StringIO()
        try: ra(load_data())
        finally: sys.stdout=old
        self.m2_txt.delete('1.0','end'); self.m2_txt.insert('1.0',buf.getvalue())

    def _m2_ai_analyze(self):
        api_key = self.m2_api_key.get().strip()
        if not api_key:
            self.m2_ai_status.config(text='请先输入 DeepSeek API Key', fg=RED)
            return

        # 统计原文
        stats_text = self.m2_txt.get('1.0', 'end-1c').strip()
        if not stats_text or '没有数据' in stats_text:
            self.m2_ai_status.config(text='没有对局数据可供分析', fg=RED)
            return

        self.m2_ai_status.config(text='正在请求 DeepSeek 分析...', fg=ORANGE)
        self.m2_ai_txt.delete('1.0','end')
        self.m2_ai_txt.insert('1.0','分析中，请稍候...')
        self.root.update_idletasks()

        prompt = self._m2_build_prompt(stats_text)
        try:
            response = self._call_deepseek(api_key, self.m2_model.get(), prompt)
            self.m2_ai_txt.delete('1.0','end')
            self.m2_ai_txt.insert('1.0', response)
            self.m2_ai_status.config(text='分析完成', fg=GREEN)
        except Exception as e:
            self.m2_ai_txt.delete('1.0','end')
            self.m2_ai_txt.insert('1.0', f'请求失败: {e}')
            self.m2_ai_status.config(text=f'分析失败: {e}', fg=RED)

    def _m2_build_prompt(self, stats_text: str) -> str:
        return f"""你是一位世界级的德州扑克教练。请根据以下玩家的对局统计数据，给出具体、可操作的改进建议。

=== 玩家对局统计 ===
{stats_text}

=== 分析要求 ===
请从以下角度逐一分析（用中文回答，控制在400字以内）：

1. **入池范围**：各位置开池加注频率是否合理？哪些位置偏紧/偏松？
2. **翻牌后激进度**：持续下注频率是否合适？哪些牌型应该更激进？
3. **弱点诊断**：转牌弃牌率是否偏高？是否存在"fit-or-fold"的问题？
4. **手牌盈利**：哪些牌型盈利最好/最差？是否需要调整这些牌型的打法？
5. **位置意识**：不同位置胜率分布是否合理？是否存在位置劣势意识不足？
6. **总体建议**：给出3条最重要、最具体的改进建议。

请用教练的口吻，直接、具体，指出数字问题并给出改进方向。"""

    def _call_deepseek(self, api_key: str, model: str, prompt: str) -> str:
        import json, urllib.request, urllib.error

        data = json.dumps({
            'model': model,
            'messages': [
                {'role': 'system', 'content': '你是一位专业的德州扑克教练，擅长数据分析。用中文回答。'},
                {'role': 'user', 'content': prompt},
            ],
            'temperature': 0.7,
            'max_tokens': 1200,
        }).encode('utf-8')

        req = urllib.request.Request(
            'https://api.deepseek.com/v1/chat/completions',
            data=data,
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {api_key}',
            },
        )

        with urllib.request.urlopen(req, timeout=60) as resp:
            result = json.loads(resp.read().decode('utf-8'))
            return result['choices'][0]['message']['content']

    # ============================================================
    # 模块三：多人AI对战 — 绿色牌桌
    # ============================================================
    def _show_m3(self):
        self._clear()
        page = self._page('模块三：多人AI对战')

        # --- 设置栏 ---
        bar = tk.Frame(page, bg=CARD_BG, highlightbackground=BORDER, highlightthickness=1)
        bar.pack(fill=tk.X)
        tk.Label(bar, text='总人数', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT, padx=(12,4))
        self.m3_n = tk.IntVar(value=6)
        ttk.Combobox(bar, textvariable=self.m3_n, values=list(range(2,11)), width=4, state='readonly').pack(side=tk.LEFT, padx=(0,12))
        _btn(bar, '开始新局', self._m3_start, GREEN, 12).pack(side=tk.LEFT, padx=(0,20))

        tk.Label(bar, text='你的动作', font=('微软雅黑',9), bg=CARD_BG, fg=HINT).pack(side=tk.LEFT, padx=(12,4))
        self.m3_act_frame = tk.Frame(bar, bg=CARD_BG); self.m3_act_frame.pack(side=tk.LEFT, pady=8)
        for t, a in [('弃牌','fold'),('过牌/跟注','call'),('加注½池','raise_h'),('加注满池','raise_p')]:
            tk.Button(self.m3_act_frame, text=t, font=('微软雅黑',9), bg=WHITE, fg=TEXT,
                      relief=tk.FLAT, borderwidth=1, padx=8, pady=4, cursor='hand2',
                      highlightbackground=BORDER, state=tk.DISABLED,
                      command=lambda act=a: self._m3_hero_act(act)).pack(side=tk.LEFT, padx=2)
        self.m3_act_btns = self.m3_act_frame.winfo_children()

        # --- 牌桌区域 ---
        self.m3_canvas = tk.Canvas(page, bg=FELT_BG, highlightthickness=2,
                                   highlightbackground=TABLE_BORDER, height=380)
        self.m3_canvas.pack(fill=tk.X, pady=(10,0))

        # --- EV建议 ---
        evf = tk.Frame(page, bg=WHITE, highlightbackground=BORDER, highlightthickness=1)
        evf.pack(fill=tk.X, pady=(8,0))
        tk.Label(evf, text='实时建议', font=('微软雅黑',10,'bold'), bg=WHITE, fg=TEXT).pack(anchor='w', padx=14, pady=(6,2))
        self.m3_adv = tk.Label(evf, text='点击「开始新局」开始', font=('微软雅黑',10), bg=WHITE, fg=HINT, wraplength=800, justify='left')
        self.m3_adv.pack(anchor='w', padx=14, pady=(0,6))

        # --- 日志 ---
        tk.Label(page, text='对局日志', font=('微软雅黑',10,'bold'), bg=BG, fg=TEXT).pack(anchor='w', pady=(8,2))
        self.m3_log = scrolledtext.ScrolledText(page, height=4, font=('微软雅黑',9), bg=WHITE,
                                                 fg=TEXT, wrap=tk.WORD, borderwidth=1, relief=tk.SOLID)
        self.m3_log.pack(fill=tk.X)

        self.m3_game = None
        self.m3_draw_table()  # 初始空桌

    # ============================================================
    # 模块三：牌桌绘制
    # ============================================================
    def _m3_draw_table(self, highlight_idx=None):
        c = self.m3_canvas
        c.delete('all')
        w = c.winfo_width() or 860
        h = 380
        cx, cy = w//2, h//2

        # 桌面椭圆
        c.create_oval(cx-320, cy-150, cx+320, cy+150, fill=FELT_LIGHT, outline=TABLE_BORDER, width=3)

        # 公牌区域
        g = self.m3_game
        if g and g.get('community'):
            c.create_text(cx, cy-40, text='公牌', font=('微软雅黑',10,'bold'), fill='white')
            for i, card in enumerate(g['community']):
                x = cx-130 + i*65
                rk, sk = _card_display(card)
                sym, color = SUIT_D.get(sk, ('?','white'))
                c.create_rectangle(x, cy-20, x+50, cy+35, fill=WHITE, outline=BORDER, width=1)
                c.create_text(x+25, cy+8, text=f'{rk}{sym}', font=('微软雅黑',18,'bold'), fill=color)
        else:
            # 空牌位
            for i in range(5):
                x = cx-130 + i*65
                c.create_rectangle(x, cy-20, x+50, cy+35, fill='#4CAF50', outline='#66BB6A', dash=(2,2))

        # 底池
        pot = g['pot'] if g else 0
        c.create_text(cx, cy+55, text=f'底池: {pot}', font=('微软雅黑',12,'bold'), fill=GOLD)

        # 玩家位置
        if not g: return
        players = g['players']
        n = len(players)
        hero_idx = g['hero_idx']

        # 椭圆参数
        rx, ry = 280, 130

        for i, p in enumerate(players):
            # 角度：hero在底部(90°)，其他人均匀分布在上半弧
            if i == hero_idx:
                angle = 90  # 底部
            else:
                # 其他玩家分布: 从-60°到240°（跳过90°）
                ai_indices = [j for j in range(n) if j != hero_idx]
                ai_pos = ai_indices.index(i)
                n_ai = n - 1
                # 分布在 -50° 到 230°
                start_a, end_a = -50, 230
                if n_ai == 1:
                    angle = 20  # 顶部偏右
                else:
                    angle = start_a + (end_a - start_a) * ai_pos / (n_ai - 1)

            rad = np.radians(angle)
            px = cx + rx * np.cos(rad)
            py = cy - ry * np.sin(rad)  # y轴向下

            # 画玩家圆
            is_hero = (i == hero_idx)
            is_acting = (i == highlight_idx)
            outline = GOLD if is_acting else (BLUE if is_hero else TABLE_BORDER)
            c.create_oval(px-28, py-28, px+28, py+28, fill='#3E2723' if not is_hero else '#1565C0',
                          outline=outline, width=3 if is_acting else 1)

            # 名字
            name = '你' if is_hero else p.get('name','AI')
            pos_name = p.get('position','')
            c.create_text(px, py-8, text=name, font=('微软雅黑',9,'bold'), fill='white')
            c.create_text(px, py+6, text=pos_name, font=('微软雅黑',8), fill='#FFD54F')

            # 动作状态
            if p.get('folded'):
                c.create_text(px, py+20, text='已弃牌', font=('微软雅黑',8), fill='#EF5350')
            elif p.get('current_bet',0) > 0:
                c.create_text(px, py+20, text=f'+{p["current_bet"]}', font=('微软雅黑',8), fill=GOLD)

        # 手牌展示
        for i, p in enumerate(players):
            if i == hero_idx:
                rad = np.radians(90)
                px, py = cx + rx*np.cos(rad), cy - ry*np.sin(rad)
                hole = p.get('hole')
                if hole:
                    r1,s1 = _card_display(hole[0])
                    r2,s2 = _card_display(hole[1])
                    sym1,c1 = SUIT_D.get(s1,('?','black'))
                    sym2,c2 = SUIT_D.get(s2,('?','black'))
                    c.create_rectangle(px-40, py+38, px-5, py+82, fill=WHITE, outline=BORDER)
                    c.create_text(px-22, py+60, text=f'{r1}{sym1}', font=('微软雅黑',16,'bold'), fill=c1)
                    c.create_rectangle(px+5, py+38, px+40, py+82, fill=WHITE, outline=BORDER)
                    c.create_text(px+22, py+60, text=f'{r2}{sym2}', font=('微软雅黑',16,'bold'), fill=c2)
            elif g.get('hand_over') and p.get('hole'):
                # 摊牌后显示AI手牌
                rad = np.radians(self._m3_angle(i, n, hero_idx))
                px, py = cx + rx*np.cos(rad), cy - ry*np.sin(rad)
                hole = p.get('hole')
                if hole:
                    r1,s1 = _card_display(hole[0])
                    r2,s2 = _card_display(hole[1])
                    sym1,c1 = SUIT_D.get(s1,('?','black'))
                    sym2,c2 = SUIT_D.get(s2,('?','black'))
                    c.create_rectangle(px-30, py+35, px, py+65, fill=WHITE, outline=BORDER)
                    c.create_text(px-15, py+50, text=f'{r1}{sym1}', font=('微软雅黑',12,'bold'), fill=c1)
                    c.create_rectangle(px+2, py+35, px+32, py+65, fill=WHITE, outline=BORDER)
                    c.create_text(px+17, py+50, text=f'{r2}{sym2}', font=('微软雅黑',12,'bold'), fill=c2)

    def _m3_angle(self, idx, n, hero_idx):
        if idx == hero_idx: return 90
        ai_indices = [j for j in range(n) if j != hero_idx]
        ai_pos = ai_indices.index(idx)
        n_ai = n-1
        if n_ai == 1: return 20
        return -50 + 280 * ai_pos / (n_ai - 1)

    # ============================================================
    # 模块三：游戏逻辑
    # ============================================================
    def _m3_start(self):
        n = self.m3_n.get()
        if n < 2: return

        rng = np.random.default_rng()
        deck = list(range(52)); rng.shuffle(deck)

        # 分配位置（随机旋转）
        if n == 2:
            pos_names = ['BTN/SB', 'BB']
        else:
            pos_names = ['BTN','SB','BB','UTG','UTG+1','MP','HJ','CO','UTG+2','MP+1'][:n]
        rot = rng.integers(0, n)  # 随机旋转位置

        players = []
        for i in range(n):
            pos = pos_names[(i + rot) % n]
            hole = (min(deck[2*i], deck[2*i+1]), max(deck[2*i], deck[2*i+1]))
            is_hero = (i == 0)  # hero固定在索引0
            ai_type = rng.choice(['lag','tight_weak','random']) if not is_hero else None
            ai = create_agent(ai_type) if not is_hero else None
            players.append({
                'name': 'AI-'+['松','紧','随'][rng.integers(0,3)] if not is_hero else '你',
                'position': pos, 'hole': hole, 'is_hero': is_hero,
                'ai': ai, 'ai_type': ai_type, 'stack': 200,
                'current_bet': 0, 'folded': False, 'acted': False,
            })

        hero_idx = 0

        # 确定盲注
        sb_idx, bb_idx = None, None
        for i, p in enumerate(players):
            pos = p['position']
            if 'SB' in pos: sb_idx = i
            if pos == 'BB': bb_idx = i

        game = {
            'players': players, 'hero_idx': hero_idx, 'n': n,
            'community': [], 'pot': 0, 'deck': deck,
            'street': 'preflop', 'hand_over': False,
            'sb_idx': sb_idx, 'bb_idx': bb_idx,
            'current_bet': 0,  # 当前轮次的最大下注
            'current_player': None,
            'dealer_idx': next(i for i,p in enumerate(players) if 'BTN' in p['position']),
        }

        # 盲注
        sb_amt, bb_amt = 1, 2
        if sb_idx is not None:
            players[sb_idx]['current_bet'] = sb_amt
            players[sb_idx]['stack'] -= sb_amt
        if bb_idx is not None:
            players[bb_idx]['current_bet'] = bb_amt
            players[bb_idx]['stack'] -= bb_amt
        game['current_bet'] = bb_amt
        game['pot'] = sb_amt + bb_amt

        self.m3_game = game
        self.m3_log.delete('1.0','end')
        self.m3_log.insert('end', f'═══ 新局开始 ({n}人) ═══\n')
        self.m3_log.insert('end', f'你是 {players[hero_idx]["position"]}\n')
        self.m3_log.insert('end', f'你的手牌: {hand_to_str(players[hero_idx]["hole"])}\n')
        self.m3_log.see('end')
        self.m3_adv.config(text='发牌中...')
        self._m3_draw_table()
        self.root.update_idletasks()

        # 翻牌前第一个行动者
        self._m3_next_player()

    def _m3_active_players(self):
        return [p for p in self.m3_game['players'] if not p['folded']]

    def _m3_next_player(self):
        g = self.m3_game
        if not g or g.get('hand_over'):
            return
        active = [i for i,p in enumerate(g['players']) if not p['folded']]
        if len(active) <= 1:
            self._m3_showdown()
            return

        street = g['street']
        order = self._m3_action_order()

        # 找到下一个未行动的玩家（还没响应当前轮最大下注的）
        next_player = None
        for idx in order:
            p = g['players'][idx]
            if not p['folded'] and (not p['acted'] or p['current_bet'] < g['current_bet']):
                next_player = idx
                break

        if next_player is None:
            self._m3_next_street()
            return

        g['current_player'] = next_player
        p = g['players'][next_player]

        st_name = {'preflop':'翻牌前','flop':'翻牌','turn':'转牌','river':'河牌'}[street]
        self._m3_draw_table(highlight_idx=next_player)

        if p['is_hero']:
            nc = g['current_bet'] - p['current_bet']
            self.m3_adv.config(text=f'{st_name} — 轮到你了 | 底池:{g["pot"]} | 需跟注:{nc}')
            self._m3_enable_hero(nc)
            self.root.after(50, self._m3_show_advice)
        else:
            self._m3_disable_hero()
            self.root.after(400, lambda idx=next_player: self._m3_ai_act(idx))

    def _m3_action_order(self):
        g = self.m3_game
        n = g['n']
        dealer = g['dealer_idx']

        if g['street'] == 'preflop':
            # UTG开始: dealer之后第3个
            # BTN→SB→BB→UTG, so UTG = (dealer+3)%n
            start = (dealer + 3) % n
        else:
            # SB开始: dealer之后第1个
            start = (dealer + 1) % n

        order = []
        for i in range(n):
            order.append((start + i) % n)
        return order

    def _m3_ai_act(self, idx):
        try:
            self._m3_ai_act_inner(idx)
        except Exception as e:
            import traceback
            self._m3_log(f'[错误] AI{idx}: {e}')
            print(traceback.format_exc())
            # 出错也继续游戏
            self.root.after(200, self._m3_next_player)

    def _m3_ai_act_inner(self, idx):
        g = self.m3_game
        if g.get('hand_over'):
            return
        p = g['players'][idx]
        ai = p['ai']
        if not ai:
            self._m3_log(f'[错误] 玩家{idx}无AI')
            self.root.after(200, self._m3_next_player)
            return

        nc = g['current_bet'] - p['current_bet']
        can_check = (nc == 0)
        street = g['street']

        # 简单决策参数
        action, amt = ai.decide(
            hole=p['hole'], community=g['community'],
            pot=g['pot'], to_call=max(nc,1),
            position='OOP', street=street, can_check=can_check,
        )

        self._m3_log(f'[{p["position"]}] {p["name"]}: {action}'
                     f'{f" {amt}" if action=="raise" else ""}')

        if action == 'fold':
            p['folded'] = True
        elif action == 'check':
            p['acted'] = True
        elif action == 'call':
            p['stack'] -= nc
            p['current_bet'] = g['current_bet']
            g['pot'] += nc
            p['acted'] = True
        elif action == 'raise':
            p['stack'] -= amt
            p['current_bet'] += amt
            g['current_bet'] = max(g['current_bet'], p['current_bet'])
            g['pot'] += amt
            p['acted'] = True
            # 加注后其他玩家需要重新响应
            for i, op in enumerate(g['players']):
                if i != idx and not op['folded']:
                    op['acted'] = False

        # 检查是否只剩英雄
        active = self._m3_active_players()
        if len(active) <= 1:
            self._m3_showdown()
            return

        self.root.after(200, self._m3_next_player)

    def _m3_hero_act(self, action):
        g = self.m3_game
        if not g or g.get('hand_over'):
            return
        p = g['players'][g['hero_idx']]
        nc = g['current_bet'] - p['current_bet']

        if action == 'fold':
            p['folded'] = True
            self._m3_log(f'[你] 弃牌')
            self._m3_showdown()
            return

        elif action == 'check':
            self._m3_log(f'[你] 过牌')

        elif action == 'call':
            p['stack'] -= nc
            p['current_bet'] = g['current_bet']
            g['pot'] += nc
            self._m3_log(f'[你] {"跟注" if nc>0 else "过牌"} {nc if nc>0 else ""}')

        elif action == 'raise_h':
            amt = int(max(g['current_bet'] + g['pot']//2, nc*2, 4))
            p['stack'] -= amt
            p['current_bet'] += amt
            g['current_bet'] = max(g['current_bet'], p['current_bet'])
            g['pot'] += amt
            self._m3_log(f'[你] 加注(半池) {amt}')
            # 加注后其他玩家需要重新响应
            for i, op in enumerate(g['players']):
                if i != g['hero_idx'] and not op['folded']:
                    op['acted'] = False

        elif action == 'raise_p':
            amt = int(max(g['current_bet'] + g['pot'], nc*3, 8))
            p['stack'] -= amt
            p['current_bet'] += amt
            g['current_bet'] = max(g['current_bet'], p['current_bet'])
            g['pot'] += amt
            self._m3_log(f'[你] 加注(满池) {amt}')
            # 加注后其他玩家需要重新响应
            for i, op in enumerate(g['players']):
                if i != g['hero_idx'] and not op['folded']:
                    op['acted'] = False

        p['acted'] = True
        self._m3_disable_hero()
        self._m3_next_player()

    def _m3_next_street(self):
        g = self.m3_game
        active = self._m3_active_players()
        if len(active) <= 1:
            self._m3_showdown()
            return

        # 重置本轮状态
        for p in g['players']:
            if not p['folded']:
                p['acted'] = False
                p['current_bet'] = 0
        g['current_bet'] = 0

        n = g['n']
        if g['street'] == 'preflop':
            g['street'] = 'flop'
            g['community'] = [g['deck'][n*2], g['deck'][n*2+1], g['deck'][n*2+2]]
        elif g['street'] == 'flop':
            g['street'] = 'turn'
            g['community'] = g['community'] + [g['deck'][n*2+3]]
        elif g['street'] == 'turn':
            g['street'] = 'river'
            g['community'] = g['community'] + [g['deck'][n*2+4]]
        else:
            self._m3_showdown()
            return

        self._m3_draw_table()
        self._m3_log(f'--- {g["street"]} --- | 公牌: {" ".join(card_to_str(c) for c in g["community"])}')
        self._m3_next_player()

    def _m3_showdown(self):
        try:
            self._m3_showdown_inner()
        except Exception as e:
            import traceback
            tb = traceback.format_exc()
            self._m3_log(f'[错误] 摊牌异常: {e}')
            self._m3_log(tb[-300:])  # 显示最后300字符的traceback
            print(tb)

    def _m3_showdown_inner(self):
        g = self.m3_game
        g['hand_over'] = True
        g['street'] = 'done'

        active = [p for p in g['players'] if not p['folded']]

        if len(active) == 1:
            winner = active[0]
            is_hero_win = winner['is_hero']
            msg = '你赢了！' if is_hero_win else f'{winner["name"]}({winner["position"]})赢了'
            result = '赢' if is_hero_win else '输'
        else:
            # 多人摊牌
            scores = []
            for p in active:
                cards = list(p['hole']) + g['community']
                score = best_5_from_7(cards)
                scores.append((score, p))
            scores.sort(key=lambda x: -x[0])
            best_score = scores[0][0]
            winners = [p for s,p in scores if s == best_score]
            hero_won = any(p['is_hero'] for p in winners)
            if len(winners) == 1:
                w = winners[0]
                msg = '你赢了！' if w['is_hero'] else f'{w["name"]}({w["position"]})赢'
            else:
                names = ','.join(w['name'] for w in winners)
                msg = f'平局: {names}'
            result = '赢' if hero_won else ('平' if any(p['is_hero'] for p in winners) else '输')

        self._m3_log(f'结果: {msg}  |  底池: {g["pot"]}')
        for p in active:
            self._m3_log(f'  {p["name"]}({p["position"]}): {hand_to_str(p["hole"])}')

        self._m3_draw_table()
        self._m3_disable_hero()
        self.m3_adv.config(text=f'本局结果: {msg}')

        # 记录CSV
        try:
            hero = g['players'][g['hero_idx']]
            cs = [card_to_str(c) for c in g['community']]
            record_hand(
                my_hand=hand_to_str(hero['hole']),
                flop=' '.join(cs[:3]) if len(cs)>=3 else '',
                turn=cs[3] if len(cs)>=4 else '', river=cs[4] if len(cs)>=5 else '',
                position=hero['position'], my_action='多人对战',
                opponent_actions=f'{g["n"]}人局 AI',
                pot_size=g['pot'], result=result,
            )
            self._m3_log('▸ 已记录到 hand_history.csv')
        except Exception as e:
            import traceback
            self._m3_log(f'[错误] 记录CSV失败: {e}')
            self._m3_log(traceback.format_exc()[-200:])

    def _m3_pot_info(self, g):
        # 在牌桌上更新底池文字
        pass  # 由_draw_table处理

    def _m3_show_advice(self):
        g = self.m3_game
        if not g or g.get('hand_over') or g.get('current_player') is None:
            return
        idx = g['current_player']
        if idx != g['hero_idx']: return
        p = g['players'][idx]
        nc = max(g['current_bet'] - p['current_bet'], 1)

        try:
            r = self.calc.calculate(p['hole'], g['community'], g['pot'], nc, '跟注')
            ev = r['ev']
            self.m3_adv.config(
                text=f'胜率: {r["equity_conditioned"]}% | EV: {ev:+.1f} | '
                     f'底池赔率: {nc/(g["pot"]+nc)*100:.0f}% | '
                     f'建议: {r["suggestion"]}',
                fg=GREEN if ev>0 else RED)
        except:
            pass

    def _m3_enable_hero(self, need_call):
        for i, b in enumerate(self.m3_act_btns):
            b.config(state=tk.NORMAL)
        if need_call == 0:
            self.m3_act_btns[0].config(text='过牌', bg=BLUE, fg='white',
                command=lambda: self._m3_hero_act('check'))
            self.m3_act_btns[1].config(state=tk.DISABLED, bg=WHITE, fg=TEXT)
            self.m3_act_btns[2].config(bg=ORANGE, fg='white')
            self.m3_act_btns[3].config(bg=RED, fg='white')
        else:
            self.m3_act_btns[0].config(text='弃牌', bg=RED, fg='white',
                command=lambda: self._m3_hero_act('fold'))
            self.m3_act_btns[1].config(text=f'跟注({need_call})', bg=GREEN, fg='white')
            self.m3_act_btns[2].config(bg=ORANGE, fg='white')
            self.m3_act_btns[3].config(bg=RED, fg='white')

    def _m3_disable_hero(self):
        for b in self.m3_act_btns: b.config(state=tk.DISABLED)

    def _m3_log(self, msg):
        self.m3_log.insert('end', msg+'\n')
        self.m3_log.see('end')
        self.root.update_idletasks()


# ============================================================
def run():
    root = tk.Tk()
    PokerApp(root)
    root.mainloop()


if __name__ == '__main__':
    run()
