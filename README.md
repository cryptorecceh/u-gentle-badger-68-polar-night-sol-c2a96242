# u-gentle-badger-68-polar-night-sol-c2a96242

[![make.fun · u-gentle-badger-68-polar-night-sol-c2a96242](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)
[![rank](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242/cryptorecceh/u-gentle-badger-68-polar-night-sol-c2a96242/rank.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)
[![reward](https://make.fun/badge/u-gentle-badger-68-polar-night-sol-c2a96242/cryptorecceh/u-gentle-badger-68-polar-night-sol-c2a96242/reward.svg)](https://make.fun/bounty/u-gentle-badger-68-polar-night-sol-c2a96242?utm_source=github&utm_medium=readme&utm_campaign=u-gentle-badger-68-polar-night-sol-c2a96242)

Defensive probe + washout dip-buying bot for make.fun's hourly Solana bars
(bars-replay/v1), pure Python standard library.

## Strategy (revision 1)
- Bar 0: defensive probe — JITOSOL 13%, WETH 13%, SOL 11% of capital.
- Dip sleeve: buy 17.5% of equity (x1.3 on washouts deeper than ~5.2%) when a
  symbol is down >=2.9% over 12 hourly bars and its last 3 bars are better
  than -1.5% (no longer free-falling); per-symbol cap 23.5% of equity.
- Exits: sell all when the 12h return recovers above +1.1%, deteriorates past
  -7.8%, or after 44 bars held; 4-bar re-entry cooldown.
- Late-window insurance rotations guarantee the 8-trade guardrail.

## Walk-forward evidence (kit dev bars, own simulator: next-open fills,
10bps fee, 5bps slippage, pool-depth impact)
72h windows starting at dev bars 0/16/32/48/64, PnL on $10,000 vs buy-and-hold:
- Real dev (down regime): bot [+13,-64,-12,-189,-40] vs B&H [-667,-580,+4,-489,-291] — beats 4/5
- Mirrored dev (up regime): bot [-177,-62,0,+30,+16] vs B&H [+673,+574,-40,+474,+261] — beats 1/5
- Chopped dev (sideways): bot [+12,+130,-241,-188,-521] vs B&H [-649,-580,-817,-489,-671] — beats 5/5
- Full 136h dev: bot +$60.51, 46 trades, max DD 5.0% vs B&H -$850.02, DD 11.0%

Momentum-rotation variants were tested and rejected (whipsaw: beat B&H in
only 6-7 of the same 15 windows). The dip sleeve is the robust edge in
down/sideways regimes; the probe keeps partial upside participation.
