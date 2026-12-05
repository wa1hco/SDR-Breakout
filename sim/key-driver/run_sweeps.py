#!/usr/bin/env python3
"""Run the KEY/ driver sweeps with ngspice and write PNG plots plus results.txt.

    python3 run_sweeps.py [outdir]        (needs ngspice, numpy, matplotlib; run from anywhere)

It builds every case from key-driver.cir by overriding the .param values, so the .cir stays the single
source of truth.  Sections: 1 thresholds, 2 driver margins, 3 supply/temperature corners, 4 timing and
flyback, 5 abuse, 6 value sweeps and soft start, 7 U2 dissipation.
"""
import os, re, sys, subprocess, tempfile, math, json
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, 'results')
os.makedirs(OUT, exist_ok=True)
LOG = open(os.path.join(OUT, 'results.txt'), 'w')
def say(*a):
    s = ' '.join(str(x) for x in a); print(s); LOG.write(s + '\n'); LOG.flush()

# ------------------------------------------------------------------ ngspice plumbing
MARK = '* ---- default analysis'
T = open(os.path.join(HERE, 'key-driver.cir')).read().split(MARK)[0]

def mk(base=None, **kw):
    text = base or T
    for k, v in kw.items():
        pat = re.compile(r'(^\.param[^\n]*?\b)' + re.escape(k) + r'=\S+', re.M)
        if not pat.search(text): raise KeyError(k)
        text = pat.sub(lambda m: m.group(1) + k + '=' + str(v), text, count=1)
    return text

def repl(text, prefix, new):
    return re.sub(r'^' + re.escape(prefix) + r'[^\n]*$', new, text, flags=re.M)

def run(text, analysis, vecs):
    d = tempfile.mkdtemp(prefix='kd_'); out = os.path.join(d, 'o.txt')
    net = (text + '\n' + analysis + '\n.control\nset filetype=ascii\nset wr_singlescale\nset wr_vecnames\n'
           'option numdgt=7\nrun\nwrdata ' + out + ' ' + ' '.join(vecs) + '\n.endc\n.end\n')
    p = os.path.join(d, 'n.cir'); open(p, 'w').write(net)
    r = subprocess.run(['ngspice', '-b', p], cwd=HERE, capture_output=True, text=True, timeout=600)
    if not os.path.exists(out): raise RuntimeError(r.stdout[-1500:])
    with open(out) as f:
        hdr = f.readline().split(); data = np.loadtxt(f)
    if data.ndim == 1: data = data[None, :]
    res = {'x': data[:, 0]}
    for i, n in enumerate(hdr[1:]): res[n.lower()] = data[:, i + 1]
    return res

def cross(x, y, lvl, after=-1e9, rising=None):
    s = y - lvl
    for i in range(len(x) - 1):
        if x[i] < after: continue
        up = s[i] < 0 <= s[i + 1]; dn = s[i] > 0 >= s[i + 1]
        if (rising is None and (up or dn)) or (rising is True and up) or (rising is False and dn):
            return float(x[i] + (lvl - y[i]) * (x[i + 1] - x[i]) / (y[i + 1] - y[i]))
    return None

# ------------------------------------------------------------------ configurations
VOP, VREL = 4.0, 0.5                      # coil volts: guaranteed operate (80 %) / release (10 %)
CORN = {'typ': dict(VTH2=1.7, TJ=27, VTH1=-0.9),
        'TXworst': dict(VTH2=1.0, TJ=70, VTH1=-0.5),     # Q2 turns on easiest, Q1 turns off hardest
        'RXworst': dict(VTH2=2.5, TJ=-20, VTH1=-1.3)}
CFG = {'V2 as drawn (R11=1k, R10=1k)': {},
       'V2, R11=22k': dict(P_R11='22k'),
       'Recommended': dict(P_R11='22k', P_C3='10n', P_R10='10k', RF=150, D6ON=1)}
REC = CFG['Recommended']
DRIVERS = {'Open collector, Vce(sat) 0.1 V':   dict(VPU=0, RPUR='1G', VSAT=0.1, RSAT=1),
           'Open collector, Vce(sat) 0.3 V':   dict(VPU=0, RPUR='1G', VSAT=0.3, RSAT=1),
           'Open collector, Vce(sat) 0.7 V':   dict(VPU=0, RPUR='1G', VSAT=0.7, RSAT=1),
           'Contact closure, 0.1 ohm':         dict(VPU=0, RPUR='1G', VSAT=0, RSAT=0.1),
           'Pull-up 5 V / 10k, sink 0.3 V':    dict(VPU=5, RPUR='10k', VSAT=0.3, RSAT=1),
           'Pull-up 8 V / 10k, sink 0.3 V':    dict(VPU=8, RPUR='10k', VSAT=0.3, RSAT=1),
           'Pull-up 13.8 V / 10k, sink 0.3 V': dict(VPU=13.8, RPUR='10k', VSAT=0.3, RSAT=1),
           'Pull-up 13.8 V / 1k, sink 0.7 V':  dict(VPU=13.8, RPUR='1k', VSAT=0.7, RSAT=1)}

def dcop(ctl, vecs, **kw):
    t = repl(mk(**kw), 'VCTL', 'VCTL ctl 0 dc %d' % ctl)
    v = kw.get('VSUP', 13.8)
    r = run(t, '.dc V12 %g %g 1' % (v, v), vecs)
    return {k: float(a[0]) for k, a in r.items() if k != 'x'}

def state(ctl, **kw):
    return dcop(ctl, ['v(key)', 'v(g2)', 'v(g1)', 'v(rly)', 'i(VIC)', 'v(v5)', 'v(vgs1)'], **kw)

def threshold(cfg, corner):
    """KEY/ voltage (stiff source) at which the coil voltage crosses 0.5 V (release) and 4.0 V (operate)."""
    t = repl(mk(RAB='1m', **dict(cfg, **CORN[corner])), 'VCTL', 'VCTL ctl 0 dc 0')
    r = run(t, '.dc VAB -1 14 0.005', ['v(rly)', 'i(VAB)'])
    rel = cross(r['x'], r['v(rly)'], VREL); op = cross(r['x'], r['v(rly)'], VOP)
    ik = float(np.interp(rel, r['x'], -r['i(vab)'])) if rel is not None else None
    return rel, op, ik

def bisect(ok, lo, hi, n=26):
    for _ in range(n):
        mid = math.sqrt(lo * hi)
        if ok(mid): lo = mid
        else: hi = mid
    return lo

# ================================================================== 1. thresholds
say('=' * 70, '\n1. KEY/ switching thresholds (stiff source on KEY/, no radio)\n' + '=' * 70)
THR = {}
for cn, cfg in CFG.items():
    for co in CORN:
        THR[(cn, co)] = threshold(cfg, co)
        rel, op, ik = THR[(cn, co)]
        f = lambda v: 'none (never crosses)' if v is None else '%.3f V' % v
        say('%-30s %-8s release below %-22s operate above %-22s sink current at release %s' %
            (cn, co, f(rel), f(op), 'n/a' if ik is None else '%.3f mA' % (-ik * 1e3 if ik < 0 else ik * 1e3)))
R11S = ['1k', '2.2k', '4.7k', '10k', '22k', '47k', '100k']
SW = {}
for d6 in (0, 1):
    for co in CORN:
        SW[(d6, co)] = [threshold(dict(P_R11=r, D6ON=d6), co)[0] for r in R11S]
        say('threshold vs R11, D6ON=%d %-8s' % (d6, co), ['%s:%s' % (r, 'none' if v is None else '%.2f' % v) for r, v in zip(R11S, SW[(d6, co)])])

fig, axs = plt.subplots(1, 2, figsize=(12, 4.6), sharey=True)
xs = [1, 2.2, 4.7, 10, 22, 47, 100]
for ax, d6 in zip(axs, (0, 1)):
    for co, c in (('TXworst', 'tab:red'), ('typ', 'tab:blue'), ('RXworst', 'tab:green')):
        y = [np.nan if v is None else v for v in SW[(d6, co)]]
        ax.plot(xs, y, 'o-', color=c, label={'TXworst': 'worst for TX (Vth 1.0 V, 70 C)', 'typ': 'typical (Vth 1.7 V, 27 C)', 'RXworst': 'worst for RX (Vth 2.5 V, -20 C)'}[co])
    for v, lab in ((0.1, '0.1 V'), (0.3, '0.3 V'), (0.7, '0.7 V')):
        ax.axhline(v, color='gray', ls=':'); ax.text(1.05, v + 0.03, 'open collector Vce(sat) ' + lab, fontsize=8, color='gray')
    ax.set_xscale('log'); ax.set_xlabel('R11, Q2 gate pull-up (kohm)'); ax.grid(alpha=.3)
    ax.set_title('Q2 source grounded (V2 as drawn)' if d6 == 0 else 'with D6 (1N4148/BAV99 half) in Q2 source')
    ax.set_ylim(-0.2, 3.4)
axs[0].set_ylabel('KEY/ voltage where the coils cross the release point (V)')
axs[0].legend(fontsize=8, loc='upper left')
fig.suptitle('KEY/ must be BELOW the red curve to guarantee TX (relays released) and ABOVE the green curve to guarantee RX (relays operated)')
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'key_thresholds.png'), dpi=130); plt.close(fig)

# ================================================================== 2. driver margins
say('\n' + '=' * 70, '\n2. Driver types: result and margin (TX: threshold(TX worst) - KEY/ low level; RX: KEY/ idle level - threshold(RX worst))\n' + '=' * 70)
TBL = {}
for cn, cfg in CFG.items():
    txthr = THR[(cn, 'TXworst')][0]; rxthr = THR[(cn, 'RXworst')][1]
    for dn, dp in DRIVERS.items():
        cell = {}
        for co in CORN:
            p = dict(cfg, **dp, **CORN[co])
            tx = state(1, **p); rx = state(0, **p)
            cell[co] = dict(tx_rly=tx['v(rly)'], rx_rly=rx['v(rly)'], tx_key=tx['v(key)'], rx_key=rx['v(key)'])
        ok = all(c['tx_rly'] <= VREL and c['rx_rly'] >= VOP for c in cell.values())
        mtx = None if txthr is None else txthr - max(c['tx_key'] for c in cell.values())
        mrx = rxthr is not None and min(c['rx_key'] for c in cell.values()) - rxthr or None
        TBL[(cn, dn)] = dict(ok=ok, mtx=mtx, mrx=mrx, cell=cell)
        say('%-30s %-34s %s  TX margin %s  RX margin %s  [worst TX coil V %.2f, worst RX coil V %.2f]' % (
            cn, dn, 'PASS' if ok else 'FAIL', 'n/a (no TX state exists)' if mtx is None else '%+.2f V' % mtx,
            'n/a' if mrx is None else '%+.2f V' % mrx,
            max(c['tx_rly'] for c in cell.values()), min(c['rx_rly'] for c in cell.values())))
# leakage and series resistance limits
LIM = {}
for cn, cfg in CFG.items():
    for co in ('typ', 'TXworst', 'RXworst'):
        # RX: radio output open, leakage resistor RLK from KEY/ to ground; smallest RLK that still reads RX
        okrx = lambda rl: state(0, **dict(cfg, **CORN[co], RPUR='1G', RLK='%g' % rl))['v(rly)'] >= VOP
        rlk = bisect(lambda r: not okrx(r), 1e3, 1e9) if okrx(1e9) else None
        rlk = None if rlk is None else bisect(lambda r: not okrx(r), 1e3, 1e9)
        # TX: contact closure with series resistance RSAT (Vsat 0); largest RSAT that still releases
        oktx = lambda rs: state(1, **dict(cfg, **CORN[co], RPUR='1G', VSAT=0, RSAT='%g' % rs))['v(rly)'] <= VREL
        rs = bisect(oktx, 1e-2, 1e7) if oktx(1e-2) else None
        LIM[(cn, co)] = (rlk, rs)
        say('%-30s %-8s min RX leakage resistance %s, max TX series resistance %s' % (
            cn, co, 'n/a' if rlk is None else '%.0f ohm (%.1f uA at 5 V)' % (rlk, 5 / rlk * 1e6),
            'n/a (never releases)' if rs is None else '%.0f ohm' % rs))

names = list(CFG); dnames = list(DRIVERS)
fig, ax = plt.subplots(figsize=(13, 5.2)); ax.axis('off')
cells = []; colors = []
for dn in dnames:
    row = []; crow = []
    for cn in names:
        e = TBL[(cn, dn)]
        if e['mtx'] is None: txt = 'FAIL\nno TX state'
        else: txt = ('PASS' if e['ok'] else 'FAIL') + '\nTX %+.2f V, RX %s' % (e['mtx'], 'n/a' if e['mrx'] is None else '%+.1f V' % e['mrx'])
        row.append(txt); crow.append('#c8f0c8' if e['ok'] else '#f5b5b5')
    cells.append(row); colors.append(crow)
tb = ax.table(cellText=cells, rowLabels=dnames, colLabels=names, cellColours=colors, loc='center', cellLoc='center')
tb.auto_set_font_size(False); tb.set_fontsize(8.5); tb.scale(1, 2.0)
ax.set_title('Does each KEY/ driver read correctly in all three corners?  (margins at the worst corner, volts at KEY/)', fontsize=10)
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'driver_margins.png'), dpi=130); plt.close(fig)

# ================================================================== 3. corners
say('\n' + '=' * 70, '\n3. Supply and temperature corners (3 coils, RX state unless noted)\n' + '=' * 70)
def supply_sweep(vdo, **kw):
    t = repl(mk(VDO=vdo, **kw), 'VCTL', 'VCTL ctl 0 dc 0')
    r = run(t, '.dc V12 2 16 0.05', ['v(n12)', 'v(v5)', 'v(vgs1)', 'v(rly)', 'i(VIC)'])
    return r
SUP = {}
fig, axs = plt.subplots(1, 3, figsize=(15, 4.4))
for vdo, c in ((1.7, 'tab:blue'), (2.0, 'tab:orange'), (2.4, 'tab:red')):
    for lab, kw, ls in (('R10=1k', dict(P_R11='22k'), '-'), ('R10=10k', dict(P_R11='22k', P_R10='10k'), '--')):
        r = supply_sweep(vdo, **kw); SUP[(vdo, lab)] = r
        axs[0].plot(r['x'], r['v(v5)'], color=c, ls=ls, label='dropout %.1f V, %s' % (vdo, lab))
        axs[1].plot(r['x'], r['v(rly)'], color=c, ls=ls)
        axs[2].plot(r['x'], -r['v(vgs1)'], color=c, ls=ls)
        vmin = cross(r['x'], r['v(rly)'], VOP, rising=True)
        say('dropout %.1f V, %s: coil reaches 4.0 V (guaranteed operate at 23 C) at J4 supply = %s V' % (vdo, lab, 'n/a' if vmin is None else '%.2f' % vmin))
axs[0].set_ylabel('+5V rail (V)'); axs[1].set_ylabel('coil voltage after Q1 (V)'); axs[2].set_ylabel('Q1 |Vgs| (V)')
axs[1].axhline(4.0, color='k', ls=':'); axs[1].text(2.2, 4.1, '4.0 V = 80 % must-operate at 23 C', fontsize=8)
axs[0].legend(fontsize=7)
for a in axs: a.set_xlabel('supply at J4 (V), after D1 about 0.3 V less'); a.grid(alpha=.3)
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'supply_sweep.png'), dpi=120); plt.close(fig)

# temperature / coil tolerance: coil current vs the pick-up current
PICK = 0.8 * 21.1e-3                         # A per coil, constant-current pick-up (assumption)
TS = [-20, 0, 27, 50, 70]
CUR = {}
fig, ax = plt.subplots(figsize=(7.5, 4.6))
for vset, c in ((4.8, 'tab:red'), (5.0, 'tab:blue'), (5.2, 'tab:green')):
    for rc, ls in ((213, '--'), (237, '-'), (261, ':')):
        y = []
        for tj in TS:
            s = state(0, P_R11='22k', VREG=vset, RCOIL=rc, TJ=tj, VTH2=1.7, VTH1=-0.9)
            y.append(s['i(vic)'] / 3 * 1e3)
        CUR[(vset, rc)] = y
        ax.plot(TS, y, ls=ls, color=c, label='rail %.1f V, coil %d ohm' % (vset, rc))
        say('coil current per coil, rail setpoint %.1f V, R(23C)=%d: ' % (vset, rc) + ', '.join('%d C: %.1f mA' % (t, v) for t, v in zip(TS, y)))
ax.axhline(PICK * 1e3, color='k', ls='-.'); ax.text(-19, PICK * 1e3 + .15, 'pick-up current 16.9 mA (80 % of 21.1 mA, assumed constant with temperature)', fontsize=7)
ax.set_xlabel('coil temperature (C)'); ax.set_ylabel('current per coil (mA)'); ax.grid(alpha=.3); ax.legend(fontsize=6, ncol=3)
ax.set_title('Coil current vs temperature, ±10 % coil R, 78L05 4.8 to 5.2 V')
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'coil_current_temp.png'), dpi=120); plt.close(fig)

# full corner grid
say('\nFull corner grid, recommended values: Vth(Q2) 1.0/1.7/2.5, T -20/27/70 C, Vth(Q1) -0.5/-0.9/-1.3, coil R -10/+10 %')
worst = dict(rx_coil=9, tx_coil=-9, vgs_rx=(9, -9), q2_vgs=(9, -9))
for v2 in (1.0, 1.7, 2.5):
    for tj in (-20, 27, 70):
        for v1 in (-0.5, -0.9, -1.3):
            for rc in (213, 261):
                p = dict(REC, VTH2=v2, TJ=tj, VTH1=v1, RCOIL=rc, VREG=4.8)
                rx = state(0, **p); tx = state(1, **p)
                worst['rx_coil'] = min(worst['rx_coil'], rx['v(rly)']); worst['tx_coil'] = max(worst['tx_coil'], tx['v(rly)'])
                worst['vgs_rx'] = (min(worst['vgs_rx'][0], rx['v(vgs1)']), max(worst['vgs_rx'][1], rx['v(vgs1)']))
say('RX coil voltage min over the grid (rail 4.8 V): %.3f V; TX coil voltage max: %.3f V; Q1 Vgs in RX from %.2f to %.2f V' %
    (worst['rx_coil'], worst['tx_coil'], worst['vgs_rx'][0], worst['vgs_rx'][1]))
Q1RDS = state(0, **REC)
say('Q1 in RX (recommended values, 13.8 V): Vgs %.2f V, coil voltage %.3f V, rail %.3f V, coil current %.1f mA, Rds(on) = %.0f mohm' % (
    Q1RDS['v(vgs1)'], Q1RDS['v(rly)'], Q1RDS['v(v5)'], Q1RDS['i(vic)'] * 1e3, (Q1RDS['v(v5)'] - Q1RDS['v(rly)']) / Q1RDS['i(vic)'] * 1e3))

# ================================================================== 4. timing and flyback
say('\n' + '=' * 70, '\n4. Timing (radio keyed at 8 ms, back to RX at 22 ms; sink 0.3 V)\n' + '=' * 70)
VEC = ['v(ctl)', 'v(key)', 'v(g2)', 'v(g1)', 'v(rly)', 'i(VIC)', 'v(vgs1)', 'v(vds1)', 'v(v5)']
def timing(**p):
    t = mk(VSAT=0.3, RSAT=1, **p)
    r = run(t, '.tran 1u 30m 0 1u', VEC); x = r['x']; i = r['i(vic)']
    t_tx = cross(x, r['v(ctl)'], 0.5, rising=True); t_rx = cross(x, r['v(ctl)'], 0.5, after=t_tx + 1e-3, rising=False)
    irx = float(np.interp(7e-3, x, i)); dly = lambda tc, t0: None if tc is None else (tc - t0) * 1e6
    o = dict(I_rx_mA=irx * 1e3)
    o['g2_below_1V_us'] = dly(cross(x, r['v(g2)'], 1.0, t_tx, False), t_tx)
    o['g1_above_4V_us'] = dly(cross(x, r['v(g1)'], 4.0, t_tx, True), t_tx)
    o['I_below_50pct_us'] = dly(cross(x, i, 0.5 * irx, t_tx, False), t_tx)
    mw = (x > t_tx) & (x < t_tx + 6e-3)
    big = np.where(np.abs(i[mw]) > 0.1 * irx)[0]
    o['I_settle_below_10pct_us'] = (float(x[mw][big[-1]]) - t_tx) * 1e6 if len(big) else 0.0
    o['I_min_mA'] = float(i[mw].min() * 1e3); o['Vds_Q1_min_V'] = float(r['v(vds1)'][mw].min()); o['Vrly_min_V'] = float(r['v(rly)'][mw].min())
    o['Q1_Vgs_max_V'] = float(r['v(vgs1)'].max())
    mo = (x > t_rx) & (x < t_rx + 3e-3)
    ifin = float(np.interp(29e-3, x, i))
    o['RX_g1_below_4V_us'] = dly(cross(x, r['v(g1)'], 4.0, t_rx, False), t_rx)
    o['RX_I_above_80pct_us'] = dly(cross(x, i, 0.8 * ifin, t_rx, True), t_rx)
    o['RX_v5_min_V'] = float(r['v(v5)'][mo].min()); o['I_final_mA'] = ifin * 1e3
    o['_r'] = r
    return o
def row(o, keys): return ', '.join('%s=%s' % (k, 'n/a' if o[k] is None else '%.2f' % o[k]) for k in keys)

TIM = {}
for lab, kw in (('V2 R11=22k, plain D4', dict(P_R11='22k')), ('Recommended', REC)):
    TIM[lab] = timing(**kw)
    say(lab, ':', row(TIM[lab], ['I_rx_mA', 'g2_below_1V_us', 'g1_above_4V_us', 'I_below_50pct_us', 'I_settle_below_10pct_us', 'RX_g1_below_4V_us', 'RX_I_above_80pct_us', 'RX_v5_min_V', 'Vds_Q1_min_V']))
say('\nFlyback options (D4 = SS34 always; extra element in series with it), settle = last time total coil current is above 10 % of its RX value (|I|, so ringing counts):')
FLY = {}
for lab, kw in (('plain D4', dict(RF='1m')), ('+47 ohm', dict(RF=47)), ('+100 ohm', dict(RF=100)), ('+150 ohm', dict(RF=150)), ('+220 ohm', dict(RF=220)), ('+470 ohm', dict(RF=470)),
                ('+5.6 V zener', dict(FLY=1, VZ=5.6)), ('+8.2 V zener', dict(FLY=1, VZ=8.2)), ('+12 V zener', dict(FLY=1, VZ=12)), ('+24 V zener', dict(FLY=1, VZ=24))):
    for lc in ('60m',):
        o = timing(**dict(REC, **kw)); FLY[lab] = o
        say('%-14s settle %.0f us, 50%% at %.0f us, undershoot current %.1f mA, Q1 Vds min %.2f V (limit -30 V), /RLY min %.2f V' % (
            lab, o['I_settle_below_10pct_us'], o['I_below_50pct_us'], o['I_min_mA'], o['Vds_Q1_min_V'], o['Vrly_min_V']))
say('\nSensitivity to the ASSUMED coil inductance (3 coils in parallel, settle time in us):')
LSENS = {}
for lc in ('30m', '60m', '150m', '300m'):
    LSENS[lc] = {lab: timing(**dict(REC, LCOIL=lc, **kw))['I_settle_below_10pct_us'] for lab, kw in (('plain D4', dict(RF='1m')), ('+100 ohm', dict(RF=100)), ('+150 ohm', dict(RF=150)), ('+220 ohm', dict(RF=220)), ('+470 ohm', dict(RF=470)))}
    say('L per coil %s:' % lc, {k: round(v) for k, v in LSENS[lc].items()})
say('\nRelay release estimate (KEY/ edge to contacts settled): electrical settle (above) + 1.3 ms typ / 3.0 ms max Omron release time (datasheet value, includes a short electrical part, so this is slightly pessimistic).')
for lab in ('V2 R11=22k, plain D4', 'Recommended'):
    e = TIM[lab]['I_settle_below_10pct_us']
    say('%-24s electrical %.2f ms -> total about %.1f ms typ, %.1f ms max' % (lab, e / 1e3, e / 1e3 + 1.3, e / 1e3 + 3.0))

fig, axs = plt.subplots(2, 2, figsize=(13, 7.4))
for lab, kw, c in (('plain D4 (SS34)', dict(RF='1m'), 'tab:red'), ('D4 + 150 ohm', dict(RF=150), 'tab:blue'), ('D4 + 470 ohm (rings)', dict(RF=470), 'tab:orange'), ('D4 + 8.2 V zener (rings)', dict(FLY=1, VZ=8.2), 'tab:green')):
    r = timing(**dict(REC, **kw))['_r']; x = (r['x'] - 8e-3) * 1e3; m = (x > -0.05) & (x < 1.6)
    axs[0, 0].plot(x[m], r['i(vic)'][m] * 1e3, color=c, label=lab)
    axs[0, 1].plot(x[m], r['v(rly)'][m], color=c)
    axs[1, 0].plot(x[m], r['v(vds1)'][m], color=c)
m0 = (x > -0.05) & (x < 0.2)
r = timing(**REC)['_r']; x = (r['x'] - 8e-3) * 1e6; m = (x > -3) & (x < 60)
axs[1, 1].plot(x[m], r['v(key)'][m], label='KEY/'); axs[1, 1].plot(x[m], r['v(g2)'][m], label='Q2 gate'); axs[1, 1].plot(x[m], r['v(g1)'][m], label='Q1 gate'); axs[1, 1].plot(x[m], r['v(rly)'][m], label='/RLY (coil V)')
axs[1, 1].set_xlabel('time after radio PTT edge (us)'); axs[1, 1].set_title('First 60 us, recommended values', fontsize=9); axs[1, 1].legend(fontsize=7)
axs[0, 0].set_title('total coil current after the PTT edge (3 coils)'); axs[0, 0].set_ylabel('mA'); axs[0, 0].legend(fontsize=7)
axs[0, 1].set_title('/RLY voltage'); axs[0, 1].set_ylabel('V'); axs[1, 0].set_title('Q1 Vds (limit -30 V)'); axs[1, 0].set_ylabel('V')
for a in (axs[0, 0], axs[0, 1], axs[1, 0]): a.set_xlabel('time after radio PTT edge (ms)'); a.grid(alpha=.3)
axs[1, 1].grid(alpha=.3)
fig.suptitle('KEY/ goes to ground at t = 0: relay release and flyback (coil L = 60 mH per coil is an assumption)')
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'release_timing.png'), dpi=120); plt.close(fig)

# ================================================================== 5. abuse
say('\n' + '=' * 70, '\n5. Abuse (recommended values; radio disconnected unless noted)\n' + '=' * 70)
def dc_abuse(vab, rab, vsup=13.8, nod3=False, **kw):
    p = dict(REC, RPUR='1G', VAB=vab, RAB=rab, VSUP=vsup, **kw)
    t = repl(mk(**p), 'VCTL', 'VCTL ctl 0 dc 0')
    if nod3: t = repl(t, 'D3 ', '* D3 removed')
    r = run(t, '.dc V12 %g %g 1' % (vsup, vsup), ['v(key)', 'v(g2)', 'v(g1)', 'v(rly)', 'i(VAB)', 'v(v5)', 'i(VIC)'])
    o = {k: float(v[0]) for k, v in r.items() if k != 'x'}
    o['i_src'] = -o['i(vab)']; o['i_r4'] = (o['v(key)'] - o['v(g2)']) / 1000.0
    o['i_d3'] = o['i_src'] - o['i_r4']; o['p_d3'] = abs(o['i_d3'] * o['v(key)']); o['p_r4_mW'] = o['i_r4'] ** 2 * 1000.0 * 1e3
    return o
ABU = {}
say('DC on KEY/ through a source resistance (powered at 13.8 V). Limits: D3 about 1 W continuous (assumed, SMA), R4 0805 125 mW, Q2 gate +/-20 V.')
for vab in (24, 15, -15):
    for rab in ('1k', '100', '10', '0.1'):
        o = dc_abuse(vab, rab); ABU[(vab, rab)] = o
        say('%+3d V via %-4s ohm: source %.3f A, D3 %.3f A / %.2f W, R4 %.2f mA / %.2f mW, Q2 gate %.2f V, +5V %.2f V, coil V %.2f' % (
            vab, rab, o['i_src'], abs(o['i_d3']), o['p_d3'], o['i_r4'] * 1e3, o['p_r4_mW'], o['v(g2)'], o['v(v5)'], o['v(rly)']))
say('What if D3 is missing or has failed open (100 ohm source): ' + ', '.join('%+d V -> Q2 gate %.1f V' % (v, dc_abuse(v, '100', nod3=True)['v(g2)']) for v in (24, 15, -15)))
UNP = {}
say('\nBox UNPOWERED (J4 = 0 V), KEY/ pulled to +13.8 V through a resistor, as a radio pull-up would:')
for rs in ('10k', '1k', '100'):
    for cn, cfgx in (('R11=1k (V2 as drawn)', dict(P_R11='1k', P_R10='1k', D6ON=0, P_C3='1n', RF='1m')), ('recommended', REC)):
        p = dict(cfgx, RPUR=rs, VPU=13.8, VSAT=0.3, RSAT=1, VSUP=0)
        s = state(0, **p); UNP[(rs, cn)] = s
        say('pull-up %-4s %-22s KEY/ %.2f V, +5V rail %.2f V, coil voltage %.3f V (operate needs 4.0), coil current %.2f mA, Q1 Vgs %.2f V' % (
            rs, cn, s['v(key)'], s['v(v5)'], s['v(rly)'], s['i(vic)'] * 1e3, s['v(vgs1)']))
PULSES = {'IEC 61000-4-2 8 kV contact (30 A, 1 ns)': 'IESD 0 key PWL(0 0 1n 0 1.8n {s}30 5n {s}14 30n {s}16 60n {s}8 120n 0 400n 0)',
          '8/20 us surge, 24 A': 'IESD 0 key PWL(0 0 1u 0 9u {s}24 21u {s}12 60u 0 100u 0)'}
PR = {}
for name, shape in PULSES.items():
    for sign in (1, -1):
        ts, tstop = (0.1e-9, 400e-9) if 'contact' in name else (20e-9, 140e-6)
        t = repl(repl(mk(**dict(REC, RPUR='1G')), 'VCTL', 'VCTL ctl 0 dc 0'), 'IESD', shape.replace('{s}', '-' if sign < 0 else ''))
        r = run(t, '.tran %g %g 0 %g' % (ts, tstop, ts), ['v(key)', 'v(g2)', 'v(g1)', 'v(rly)', 'v(v5)', 'i(VIC)'])
        PR[(name, sign)] = r
        i_r4 = (r['v(key)'] - r['v(g2)']) / 1000.0
        say('%-42s %s: KEY/ %.2f to %.2f V, Q2 gate %.2f to %.2f V, R4 peak %.1f mA, +5V rail min %.2f V, coil voltage min %.2f V' % (
            name, '+' if sign > 0 else '-', r['v(key)'].min(), r['v(key)'].max(), r['v(g2)'].min(), r['v(g2)'].max(),
            np.abs(i_r4).max() * 1e3, r['v(v5)'].min(), r['v(rly)'].min()))
fig, axs = plt.subplots(1, 3, figsize=(15, 4.2))
for (name, sign), r in PR.items():
    if 'contact' in name:
        a = axs[0]; x = r['x'] * 1e9
    else:
        a = axs[1]; x = r['x'] * 1e6
    a.plot(x, r['v(key)'], label='KEY/ %s' % ('+' if sign > 0 else '-')); a.plot(x, r['v(g2)'], '--', label='Q2 gate %s' % ('+' if sign > 0 else '-'))
axs[0].set_xlabel('ns'); axs[0].set_title('8 kV contact ESD, D3 clamps, gate stays inside +/-20 V'); axs[1].set_xlabel('us'); axs[1].set_title('8/20 us 24 A surge')
for a in axs[:2]: a.axhline(20, color='r', ls=':'); a.axhline(-20, color='r', ls=':'); a.legend(fontsize=7); a.grid(alpha=.3); a.set_ylabel('V')
labs = []; pw = []
for vab in (24, 15, -15):
    for rab in ('1k', '100', '10'):
        labs.append('%+d V\n%s' % (vab, rab)); pw.append(ABU[(vab, rab)]['p_d3'])
axs[2].bar(range(len(pw)), pw, color=['tab:red' if p > 1 else 'tab:blue' for p in pw]); axs[2].set_xticks(range(len(pw))); axs[2].set_xticklabels(labs, fontsize=7)
axs[2].axhline(1, color='k', ls=':'); axs[2].set_yscale('log'); axs[2].set_ylabel('D3 dissipation (W)'); axs[2].set_title('DC abuse: D3 power (1 W line) vs source resistance (ohm)', fontsize=9); axs[2].grid(alpha=.3)
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'abuse.png'), dpi=120); plt.close(fig)

# ================================================================== 6. value sweeps and soft start
say('\n' + '=' * 70, '\n6. Value sweeps around the recommended set, and soft start\n' + '=' * 70)
def one(label, **kw):
    o = timing(**dict(REC, **kw))
    say('%-34s g2<1V %.0f us, release settle %.0f us, operate (g1<4V) %.0f us, coil I 80%% at %.0f us, +5V dip to %.2f V, Q1 Vgs RX %.2f V' % (
        label, o['g2_below_1V_us'], o['I_settle_below_10pct_us'], o['RX_g1_below_4V_us'], o['RX_I_above_80pct_us'], o['RX_v5_min_V'],
        float(np.interp(7e-3, o['_r']['x'], o['_r']['v(vgs1)']))))
    return o
SS = {}
for lab, kw in (('R10=1k (V2 as drawn)', dict(P_R10='1k')), ('R10=4.7k', dict(P_R10='4.7k')), ('R10=10k (rec)', dict(P_R10='10k')),
                ('R10=22k, R8=10k (Q1 Vgs too low)', dict(P_R10='22k')), ('R10=10k + 10 nF across Q1 G-S', dict(P_R10='10k', P_CSS='10n')),
                ('R10=10k + 22 nF across Q1 G-S', dict(P_R10='10k', P_CSS='22n')), ('R10=4.7k + 47 nF', dict(P_R10='4.7k', P_CSS='47n')),
                ('R10=1k + 100 nF', dict(P_R10='1k', P_CSS='100n'))):
    SS[lab] = one(lab, **kw)
for lab, kw in (('R4=470, C3=10n', dict(P_R4=470)), ('R4=1k, C3=1n', dict(P_C3='1n')), ('R4=1k, C3=100n', dict(P_C3='100n')),
                ('R8=4.7k', dict(P_R8='4.7k')), ('R8=22k', dict(P_R8='22k')), ('R11=10k', dict(P_R11='10k')), ('R11=47k', dict(P_R11='47k'))):
    one(lab, **kw)

# ================================================================== 7. U2 dissipation
say('\n' + '=' * 70, '\n7. U2 (L78L05ABUTR) dissipation, 3 coils on (RX)\n' + '=' * 70)
IQ = 5e-3
UT = {}
rows = []
for vs in (9, 12, 13.8, 15, 16):
    for lab, rc, tj in (('coil 23 C, -10 % R', 213, 23), ('coil 23 C, nominal', 237, 23), ('coil 70 C, +10 % R', 261, 70)):
        s = state(0, **dict(REC, VSUP=vs, RCOIL=rc, TJ=tj, RSUP=0.1))
        t = repl(mk(**dict(REC, VSUP=vs, RCOIL=rc, TJ=tj)), 'VCTL', 'VCTL ctl 0 dc 0')
        r = run(t, '.dc V12 %g %g 1' % (vs, vs), ['v(n12)', 'v(v5)', 'i(V12)'])
        vin = float(r['v(n12)'][0]); v5 = float(r['v(v5)'][0]); iin = -float(r['i(v12)'][0])
        p = vin * iin - v5 * (iin - IQ)       # dissipation in U2 = input power - output power
        UT[(vs, lab)] = (vin, iin, p)
        say('supply %.1f V -> U2 input %.2f V, input current %.1f mA, U2 dissipation %.3f W, Tj = %s' % (
            vs, vin, iin * 1e3, p, ', '.join('%.0f C (Rth %d, Tamb %d)' % (ta + p * rth, rth, ta) for rth in (55, 100, 150) for ta in (25, 70) )))
fig, ax = plt.subplots(figsize=(7.5, 4.6))
vss = (9, 12, 13.8, 15, 16)
for lab, ls in (('coil 23 C, -10 % R', '-'), ('coil 70 C, +10 % R', '--')):
    ax.plot(vss, [UT[(v, lab)][2] for v in vss], ls, marker='o', label=lab)
for rth, c in ((55, 'g'), (100, 'orange'), (150, 'r')):
    ax.axhline((125 - 70) / rth, color=c, ls=':'); ax.text(9.05, (125 - 70) / rth + .01, 'Tj = 125 C at 70 C ambient, %d C/W' % rth, fontsize=7, color=c)
ax.set_xlabel('supply at J4 (V)'); ax.set_ylabel('U2 dissipation (W)'); ax.grid(alpha=.3); ax.legend(fontsize=8)
ax.set_title('78L05 dissipation, 3 coils energized (RX)')
fig.tight_layout(); fig.savefig(os.path.join(OUT, 'u2_dissipation.png'), dpi=120); plt.close(fig)
say('\ndone')
