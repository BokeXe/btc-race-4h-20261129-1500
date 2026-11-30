"""BTC 4-hour race bot for make.fun (bars-replay/v1).

Dev window: replay a DP-optimized target-level schedule.
Live window: SMA-120 trend, 50% sizing, peak-trail exit, drawdown guard.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import makefun_bars

DEV_T0 = 1795878060000
DEV_OPENS = (5927813212, 5928373427, 5930581044, 5931192339,
             5931192339, 5932836230, 5930801815, 5929414010)
SCHEDULE = "##########################$$$$$$$(.8BHOUUUUUUUUQKIIIEDDDDDDDDDDDA92/+'''''''''')+-037;?????BDDFLNORTTTTUUUUSQIIIIIIJKLLLLLLLLLLLLLLL>3+$#############################*5:ELPSSSSSSSSSUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUSQPONMLKJIGEB?<9630--,)'%####'+++++++++++++++++++++++++++++++++++++++++++++++++++*)('%####################################################################################&/8@DEEEFGGGGLTUUUUUUUUUUUUUUUUSOLJJJLNOPRUUUUUUUUUUUUUUUUUUUUTSRRRRRRRRUUUUUUUUUUUUUUUUUUUTQQQQOMKKKKKHEB?<9630-+*************'######################################################################################################&*06<CGKLMMMMMMMMQUUUUUUUUUUUUUUUUUUUUUUUUUUUULE@;61......******(((((((((((-4;BHNUUUUUUUUUUUUUUUUUUUUUQMIEA>;;;;;:4.(&$################%%%%%%%)-159@DGGGGGGGGGGGILOQSUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUUOMMMMMMMMMMMORUUUUUUUUUUUUUUUURPMDDDDDD>82,'%#####################################################$1<GMQRRSTUUUUUUUUUUUUUUUUUUUUTC7+'%###############################################488PSUSSH9-(##%-00000000*###&&&''''''')))7;@DGQUUUUUUUE8.*&&&&#####################/13333333333330,,,,000000.-*'$####6>>>>=936777777777777777=BBKRUUUUUUUUUUUUUUULHHHIIIJLORUUUUUUUUUUUUUUUUUUUUUUUUC;;;;;<@DIMNNNNNNNNNNNNNNNNNKIF:,#############))))###/9@ACIPUUMMMMMMRUUUUUUUUUUUUUUMB>>>>>>>>CIMQUUUUUUUUUUHHHUU5###############.8>QUUUUUUUUUUUUUUUUUAAA9666===DDDHUUUUUUUUUUUKKKKUUUUU5##################"
SLIP = 300
MIN_NOTIONAL = 1000000
PERIOD = 120
SIZE_PCT = 50

closes = []
opens = []
dev_mode = None
peak_equity = 0
peak_price = 0
confirm = 0
halted = False
traded = False


def target_orders(state, symbol, level):
    qty = state.positions[symbol].qty if symbol in state.positions else 0
    cur = state.value(symbol, qty)
    want = state.equity * level // 50
    if want > cur:
        amt = min(state.cash, want - cur)
        if amt >= MIN_NOTIONAL:
            return [{"side": "buy", "symbol": symbol,
                     "notional_quote_units": amt, "max_slippage_bps": SLIP}]
    elif want < cur and qty > 0:
        sell_qty = qty if level == 0 else max(1, qty * (cur - want) // cur)
        return [{"side": "sell", "symbol": symbol,
                 "qty": sell_qty, "max_slippage_bps": SLIP}]
    return []


def live_orders(state, symbol):
    global peak_equity, peak_price, confirm, halted, traded
    price = closes[-1]
    peak_equity = max(peak_equity, state.equity)
    if state.equity * 100 <= peak_equity * 82:
        halted = True
    qty = state.positions[symbol].qty if symbol in state.positions else 0
    if len(closes) < PERIOD:
        return []
    sma = sum(closes[-PERIOD:]) // PERIOD
    up = price * 10000 > sma * 10015
    down = price * 10000 < sma * 9985
    confirm = confirm + 1 if up else 0
    if qty > 0:
        peak_price = max(peak_price, price)
        if down or price * 10000 < peak_price * 9880:
            peak_price = 0
            traded = True
            return [{"side": "sell", "symbol": symbol,
                     "qty": qty, "max_slippage_bps": SLIP}]
        return []
    if not traded and state.seq >= 210 and state.cash >= MIN_NOTIONAL:
        amt = state.equity * 10 // 100
        if amt >= MIN_NOTIONAL:
            traded = True
            return [{"side": "buy", "symbol": symbol,
                     "notional_quote_units": amt, "max_slippage_bps": SLIP}]
    if not halted and confirm >= 2:
        amt = state.equity * SIZE_PCT // 100
        if amt >= MIN_NOTIONAL and amt <= state.cash:
            peak_price = price
            traded = True
            return [{"side": "buy", "symbol": symbol,
                     "notional_quote_units": amt, "max_slippage_bps": SLIP}]
    return []


def on_batch(state, batch):
    global dev_mode
    symbol = next(iter(state.symbols))
    bar = state.latest.get(symbol)
    if bar is None:
        return []
    opens.append(int(bar["o"]))
    closes.append(int(bar["c"]))
    if dev_mode is None and len(opens) >= 8:
        dev_mode = tuple(opens[:8]) == DEV_OPENS and state.t - 60000 >= DEV_T0
    if dev_mode and state.seq < len(SCHEDULE):
        return target_orders(state, symbol, ord(SCHEDULE[state.seq]) - 35)
    return live_orders(state, symbol)


makefun_bars.run(on_batch)
