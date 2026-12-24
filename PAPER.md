# Liquidity concentration, execution priority and forced sales

## Design

We compare four rules on matched synthetic paths. The choice is a constrained welfare problem. An LP compares fees to adverse selection, an impatient trader minimizes execution shortfall and a competitive arbitrageur removes price differences up to marginal costs. Borrower defaults create externalities because each sale changes the valuation used to test the next portfolio. The experiment holds liquidity and demand fixed to measure these channels at short horizons.

## Tick geometry and accounting

Write $P$ in Y per X, $s=\sqrt P$ and $s_i=1.0001^{i/2}$ for integer ticks from −887272 through 887272. The inverse chooses the largest tick with $s_i\le s$ by binary search. A position of liquidity $L$ between roots $a,b$ uses $t=\max(a,\min(b,s))$. Its principal satisfies

$$x=L(1/t-1/b),\quad y=L(t-a),\quad (x+L/b)(y+La)=L^2.$$

A price increase consumes $L(s'-s)$ net Y and releases $L(1/s-1/s')$ X. A decrease reverses those changes. The active depth sums all positions containing the next open segment. At an endpoint a downward move includes the upper boundary and an upward move includes the lower. For gross input $q$ and retained fraction $g=1-f$, update $s'=s+gq/L$ for Y input or $1/s'=1/s+gq/L$ for X input. Clip at the next initialized tick, recompute depth and continue with unspent input. A segment credits $fqL_i/L$ in input tokens to each active LP. Principal changes and credits exactly offset external token flows in real arithmetic. Minting deposits the clamped amounts. Burning redeems proportional principal and collects fees.

The model uses continuous token units with 72 significant decimal digits. Tests compare each token separately with absolute tolerance $10^{-57}$ on generated fixtures. Solidity integer rounding, gas, protocol fees and traversing empty liquidity gaps are outside the specification. An order that cannot fill across contiguous depth fails before commit.

## Loss versus rebalancing

Define fee-free efficient value $V(P)=Px(\sqrt P)+y(\sqrt P)$. Inside a range $V'=x$ and $V''=-L/(2P^{3/2})$. Outside it the value is linear. Across an external move $P\to Q$, a discrete portfolio holding the previous delta and rebalancing at the new mark gains relative to the efficient AMM by

$$D(P,Q)=V(P)+x(\sqrt P)(Q-P)-V(Q)\ge0.$$

Concavity gives the sign even across several ticks. Sum these gaps separately for each position. For $dP/P=\mu dt+\sigma dW$, Itô's formula gives continuous loss $-V''(P)d[P]/2=L\sqrt P\sigma^2dt/4$ inside the band and zero in the exterior. At jumps add the finite gap. The delta is continuous at the boundaries. Symmetric shocks of magnitude $P\sigma\sqrt{dt}$ test convergence to the diffusion rate. The diffusion column integrates the left-point baseline with $\sigma=0.008$ per square-root minute. Jump risk and conditioning on the crash endpoint make this a benchmark only. The realized discrete series uses identical external marks for every policy.

LP excess in bp is $10^4(\text{terminal marked fees}-\sum D)/V_0$. Actual NAV return includes inventory at the final AMM root marked externally, plus terminal fees, divided by starting capital, less one. These measures differ because of directional exposure and terminal mispricing. Subtracting LVR again from NAV would double count part of the loss.

## Optimization and clearing

For an individual pool, the output as a function of gross input is increasing and concave. Its derivative is $g(s')^2$ for X input and $g/(s')^2$ for Y input. These derivatives agree across adjoining ticks. For a directed simple cycle with distinct pools the composition remains concave, so maximize output minus input by bisecting the product of marginal rates towards one. Reject infeasible upper sizes and include the zero trade. Enumerating all simple cycles through the chosen numeraire also covers parallel pools. The search is exponential in graph size and uses 160 bisections per profitable route. Its scope is one best cycle under a capital bound. Simultaneous split routing with shared capacity would require a joint program. The stress runs use the special case of an unlimited external venue per asset. With external mark $M$, no marginal trade pays inside $[g_Y M,M/g_X]$. Arbitrage moves to the nearest edge when outside.

For the offline ordering experiment let $F(q)$ be cumulative output for net forward input $q$, $z$ gross leading size, $v$ net victim order and $h$ the reverse retention. The victim receives $F(gz+v)-F(gz)$, decreasing in $z$ by concavity. Require at least 99.2% of the unperturbed quote. Closing the entire initial inventory leaves net coordinate

$$u=F^{-1}(F(gz+v)-hF(gz)),\qquad \Pi(z)=gz+v-u-z.$$

Within a segment starting at $q_0$ with virtual input reserve $R$ and $K=L^2$, $F(q)=F(q_0)+K/R-K/(R+q-q_0)$. In one segment profit is quadratic over quadratic. The code checks stationary points and the binding size limit. Across ticks partition at crossings of $gz$ and $gz+v$. On each piece the residual output is quadratic over quadratic. Check the victim bound, every possible reverse-band boundary and roots of the profit derivative after clearing denominators (degree at most four). Recursive derivative partitioning and bisection isolate sign changes and retain critical points for repeated roots. Replay candidates against the actual pool with a relative inward offset of $10^{-50}$ for feasibility. This is numerical continuous optimization with Decimal arithmetic. The optional lot mode enumerates the finite feasible grid. The capital cap is 15,000 input units. No priority payments or financing costs enter gross surplus.

Static charges 30 bp. Adaptive adds $\min(0.017,\sqrt{w_t}/2)$ where $w_t=0.85w_{t-1}+0.15r_t^2$ starts at zero and $r_t$ is the external simple return. Directional adds $\min(0.017,|r_t|/2)$ only to Y buys of X on positive returns or X sales on negative returns. Fees stay fixed for the minute.

Batch clears both orders simultaneously. Express the side with excess value at spot as input $A$, opposing input $B$ and residual AMM output $G(d)$ inclusive of 30 bp fees. Solve $G(d)(A-d)=Bd$ for positive residual $d$ by 100 bisections when excess persists after fees. Since $G(d)/d$ falls while $B/(A-d)$ rises, the root is unique. Otherwise cross internally. Payouts $B+G(d)$ and $A-d$ imply a common exchange ratio. Atomic clearing removes intra-batch ordering by assumption. External arbitrage and forced sales still execute separately.

## Contagion and identification

Each of 400 accounts starts with 700–2,200 units of collateral value, ETH weight uniform from 10% to 90%, BTC for the rest and USD debt at a uniform initial LTV from 38% to 76%. At AMM marks $P_i$, $C=\sum c_iP_i$, LTV is $D/C$ and health is $0.82C/D$. When health falls below one, a protocol backstop seizes fraction $\min(1,1.05D/C)$ across assets. It sells the wave's pooled quantities through the live AMMs and allocates cash pro rata by asset. Cash above debt funds the liquidation incentive. Positive unpaid debt is written off immediately. A full close removes each affected account. Reprice survivors and repeat until healthy, at most 400 nonempty rounds. This stylized backstop accepts losses and uses instantaneous spot oracles. Delayed oracles, interest and partial close factors would change propagation.

Both markets start at one. Liquidity is 1.5 million on ticks [−60000,30000], 0.9 million on [−7000,4000] and 1.2 million on [−1800,1800]. Seeds 0–11 each supply 60 one-minute log increments per asset

$$-0.008^2/2+0.008(0.8Z_t+0.6Z_{i,t})+I_tJ_t.$$

The normals are independent standard draws, $I$ is a shared Bernoulli event with probability 0.04 and $J$ is a shared normal jump with mean −0.025 and SD 0.05. Crash adds a constant per asset to the 60 increments so their sum equals $\log(0.6)$, then sets the terminal mark exactly. This is a conditioned stress path. Random draws use Python binary floats before conversion to Decimal. Each policy sees common draws.

Each minute updates marks, aligns pools, executes one gross X sale then one gross Y buy per market (independent uniform integers 1,000–20,000) or their batch, aligns again and finally liquidates without intervening arbitrage. Execution cost is external value in less external value out divided by gross marked trader input in bp. MEV sums external arbitrage and ordering profits in USD. Transfers overlap across metrics and should not be summed as independent social costs.

## Arithmetic means across 12 paths per cell

<!-- simulation -->

| Scenario | Policy | LP excess (bp) | LP NAV (%) | Execution cost (bp) | MEV (USD) | Sandwich (USD) | Closures | Shortfall (USD) |
|---|---|---|---|---|---|---|---|---|
| Jump | Static | 6.67 | -2.95 | 95.07 | 19,507.52 | 4,333.99 | 32.67 | 0.00 |
| Jump | Adaptive | 19.81 | -2.82 | 90.20 | 9,546.88 | 44.06 | 27.25 | 0.00 |
| Jump | Directional | 15.00 | -2.87 | 81.66 | 10,444.21 | 1,256.59 | 28.83 | 0.00 |
| Jump | Batch | -16.63 | -3.18 | 16.88 | 15,185.93 | 0.00 | 32.67 | 0.00 |
| Crash | Static | 2.15 | -22.35 | 107.06 | 21,015.67 | 6,014.21 | 282.75 | 0.00 |
| Crash | Adaptive | 24.48 | -22.12 | 115.41 | 10,915.80 | 95.83 | 279.67 | 0.00 |
| Crash | Directional | 16.91 | -22.20 | 103.85 | 12,433.41 | 2,235.59 | 280.08 | 0.00 |
| Crash | Batch | -15.90 | -22.53 | 22.78 | 15,005.96 | 0.00 | 282.75 | 0.00 |

<!-- simulation -->

![Policy comparisons](reports/figures/welfare.svg)

![Feedback within a minute](reports/figures/spiral.svg)

At minute 37 on crash seed 3 under Static, the cumulative liquidation count moves from 140 to 161 on the first wave and reaches 180 by wave seven. ETH spot falls from 0.73883 to 0.72740 while its external mark stays at 0.74105. Thus 19 additional accounts fail during repricing. Zero shortfall throughout the sampled paths reflects collateral buffers and immediate settlement. A separate underwater unit test exercises loss realization.

## Equilibrium interpretation and recommendation

At given depths and exogenous demand, a competitive arbitrageur's marginal profit vanishes at the fee boundary. Searcher competition can transfer gross rents to validators. LP participation requires expected fee income to cover LVR plus opportunity cost, and a trader with elastic demand trades only while surplus covers execution costs. Increasing the fee widens the no-trade region, reduces some adverse flow and can worsen immediacy. Batch crossing reduces AMM volume and therefore fee income. An LP exit response could amplify forced-sale impact. Endogenous entry, demand elasticity and a long-run fixed point are unidentified here.

For a concrete decision rule, minimize worst-scenario mean MEV across the four candidates subject to nonnegative mean LP excess and mean execution cost below 120 bp in each scenario. Adaptive wins. Tightening the cap to 105 bp selects Directional. Batch minimizes mean execution costs but fails the LP constraint, so an auction designer would need to evaluate LP compensation. These are ex post choices under illustrative thresholds. Twelve paths give limited tail coverage and do not establish a universal optimum.

## References

- Adams et al., *Uniswap v3 Core* (2021). https://uniswap.org/whitepaper-v3.pdf
- Milionis et al., *Automated Market Making and Loss-Versus-Rebalancing*. https://arxiv.org/abs/2208.06046
- Angeris et al., *Optimal Routing for Constant Function Market Makers*. https://arxiv.org/abs/2204.05238
- Budish, Cramton and Shim, *The High-Frequency Trading Arms Race* (2015). https://doi.org/10.1093/qje/qjv027
