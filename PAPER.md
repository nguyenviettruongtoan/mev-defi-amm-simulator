# Liquidity concentration, execution priority and forced sales · v2

## Design

We compare four rules on matched synthetic paths. The choice is a constrained welfare problem. An LP compares fees to adverse selection, an impatient trader minimizes execution shortfall and a competitive arbitrageur removes price differences up to marginal costs. Borrower defaults create externalities because each sale changes the valuation used to test the next portfolio. The experiment holds liquidity and demand fixed to measure these channels at short horizons.

## Tick geometry and accounting

Write $P$ in Y per X, $s=\sqrt P$ and $s_i=1.0001^{i/2}$ for integer ticks from −887272 through 887272. The inverse chooses the largest tick with $s_i\le s$ by binary search. A position of liquidity $L$ between roots $a,b$ uses $t=\max(a,\min(b,s))$. Its principal satisfies

$$x=L(1/t-1/b),\quad y=L(t-a),\quad (x+L/b)(y+La)=L^2.$$

A price increase consumes $L(s'-s)$ net Y and releases $L(1/s-1/s')$ X. A decrease reverses those changes. The active depth sums all positions containing the next open segment. At an endpoint a downward move includes the upper boundary and an upward move includes the lower. For gross input $q$ and retained fraction $g=1-f$, update $s'=s+gq/L$ for Y input or $1/s'=1/s+gq/L$ for X input. Clip at the next initialized tick, recompute depth and continue with unspent input. A segment credits $fqL_i/L$ in input tokens to each active LP. Principal changes and credits exactly offset external token flows in real arithmetic. Minting deposits the clamped amounts. Burning redeems proportional principal and collects fees.

Reference calculations use continuous token units with 72 significant decimal digits. Tests compare each token separately with absolute tolerance $10^{-57}$ on generated fixtures. Solidity integer rounding, gas, protocol fees and traversing empty liquidity gaps are outside the specification. An order that cannot fill across contiguous depth fails before commit.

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

Both markets start at one. Liquidity is 1.5 million on ticks [−60000,30000], 0.9 million on [−7000,4000] and 1.2 million on [−1800,1800]. Seeds 0–99 each supply 60 one-minute log increments per asset

$$-0.008^2/2+0.008(0.8Z_t+0.6Z_{i,t})+I_tJ_t.$$

The normals are independent standard draws, $I$ is a shared Bernoulli event with probability 0.04 and $J$ is a shared normal jump with mean −0.025 and SD 0.05. Crash adds a constant per asset to the 60 increments so their sum equals $\log(0.6)$, then sets the terminal mark exactly. This is a conditioned stress path. Random draws use Python binary floats before conversion to Decimal. Each policy sees common draws.

Each minute updates marks, aligns pools, executes one gross X sale then one gross Y buy per market (independent uniform integers 1,000–20,000) or their batch, aligns again and finally liquidates without intervening arbitrage. Execution cost is external value in less external value out divided by gross marked trader input in bp. MEV sums external arbitrage and ordering profits in USD. Transfers overlap across metrics and should not be summed as independent social costs.

### v2 treatment design

We pair seeds 0–99 across all policy, oracle and withdrawal choices. A seed fixes the 400 initial loans, Gaussian increments, jump draws and incoming orders. Three scenarios, four mechanisms, three oracles and two flight rules give 72 cells with 100 independent paths per cell. There are 7,200 market hours and 43,200 LP records. Reusing the same draws within a seed is deliberate. A borrower, minute or LP is never treated as an independent path.

Extreme scales every initial liquidity band to 40% of the reference depth. Minute 40 adds a common log shock $\log(0.68)$ before imposing the endpoint constraint. For both conditioned paths we add $(\log P_{60}-\sum_t r_t)/60$ to each raw log increment of each asset, targeting 0.60 in Crash and 0.40 in Extreme. The minute-40 realized change also includes diffusion, jumps and drift correction. The depth and discontinuity change together in Extreme, so cross-scenario differences cannot identify their separate effects. Depth was selected in pilot runs to produce stressed liquidation at the shock.

**Oracle eligibility.** Spot uses current AMM marks after each sale. A window of length $w$ uses the arithmetic mean of the current pre-liquidation mark and the preceding $w-1$ post-liquidation minute closes, padded with one before minute one. Freeze this TWAP through the minute. All arms size seizure at the current executable pool spot before each wave, so changing an oracle affects eligibility while the collateral sizing rule stays fixed. Loan thresholds use both assets. Eligibility remains frozen under TWAP, hence zero secondary rounds in a minute follows mechanically. Delayed sales may propagate through future oracle closes. We therefore also count accounts with health at least one at contemporaneous external marks when closed, a proxy for premature sales. Secondary closures count borrowers closed in rounds two and later. These two counts can overlap. Here realized bad debt means the gross backstop deficit on the seized tranche at settlement, with no later recourse. Residual collateral returns to the borrower. Delayed, still-open loans at minute 60 are excluded from realized shortfall.

**Endogenous exit.** After the last wave at minute $t$, compute new fees marked at that minute's external prices less incremental discrete LVR across all LPs. Starting at minute five, if the sum over the last five completed minutes falls below −1 bp of initial LP capital, burn 40% of every position once. The rule pools LP signals across both assets. It is a stylized common withdrawal shock with endogenous timing. Principal and collected fees remain in separate token balances at terminal marks. Only remaining liquidity earns future fees and LVR. An exit triggered by the shock at minute 40 can affect trading from minute 41 onward. Flight contrasts compare assigning the rule to all paths, including those that never exit. They avoid conditioning on an outcome caused by the policy.

**Computation.** Bulk simulations use 32 significant decimal digits, 64 batch bisections and a relative inward offset of $10^{-22}$ for continuous order sizes. Numerical unit tests use 72 digits, 100 bisections and $10^{-50}$. Tick roots are cached separately by precision. A descending critical-price index skips accounts that must be healthy at the lower of the two marks. Matched cells reuse order execution only at identical minute, asset, depth and root within the same seed, policy and scenario. Reference tests replay a subset without caching at full precision. Inference converts endpoints to float64. Path archives quantize prices to five decimals and deficits to cents only for display.

**Inference.** Each interval below reports mean [2.5th, 97.5th percentiles] from 5,000 seed bootstrap replicates. A multinomial weight vector resamples 100 paths with replacement and is shared across cells. For paired effects form treatment minus baseline within seed before resampling. For each metric we also test zero paired effect by independently flipping the signs of the 100 differences 9,999 times. Compare absolute sums with a relative tie tolerance of $10^{-12}$, adding one to numerator and denominator. The sign-flip reference assumes exchangeable signs under the null. The common NumPy generator seed is 20261225. Apply Holm step-down correction within each metric and fixed treatment stratum over six policy pairs, three oracle pairs, or four policy-specific flight effects. Intervals are pointwise. Multiplicity across endpoints and scenarios remains exploratory. Zero observed losses yield degenerate bootstrap intervals and do not bound unobserved tail risk.

[Full cell estimates](reports/summary.csv) · [All paired tests](reports/paired.csv) · [Path endpoints](reports/runs.csv)

## Results

<!-- simulation -->

### Fixed LPs and spot eligibility

| Scenario | Policy | LP excess (bp) | Execution cost (bp) | MEV (USD) | Shortfall (USD) |
|---|---|---|---|---|---|
| Jump | Static | 4.75 [0.67, 8.46] | 95.24 [94.48, 95.98] | 20,817.62 [18,352.49, 23,541.59] | 0.00 [0.00, 0.00] |
| Jump | Adaptive | 19.44 [17.49, 21.18] | 92.99 [90.05, 96.09] | 10,585.11 [8,909.51, 12,437.73] | 0.00 [0.00, 0.00] |
| Jump | Directional | 14.27 [11.43, 16.81] | 83.19 [82.09, 84.27] | 11,504.57 [9,770.94, 13,457.29] | 0.00 [0.00, 0.00] |
| Jump | Batch | -18.14 [-22.08, -14.61] | 17.60 [17.16, 18.02] | 16,506.20 [14,077.35, 19,180.16] | 0.00 [0.00, 0.00] |
| Crash | Static | -1.13 [-4.29, 1.71] | 108.79 [108.02, 109.55] | 23,478.54 [21,482.38, 25,750.79] | 0.00 [0.00, 0.00] |
| Crash | Adaptive | 23.23 [21.45, 24.78] | 119.81 [117.25, 122.46] | 13,117.73 [11,741.17, 14,678.69] | 0.00 [0.00, 0.00] |
| Crash | Directional | 14.94 [12.45, 17.20] | 106.20 [105.00, 107.36] | 14,270.91 [12,837.35, 15,928.53] | 0.00 [0.00, 0.00] |
| Crash | Batch | -18.90 [-22.07, -16.09] | 24.25 [23.64, 24.85] | 17,426.33 [15,430.72, 19,672.50] | 0.00 [0.00, 0.00] |
| Extreme | Static | -177.98 [-182.92, -173.72] | 163.36 [161.72, 164.99] | 101,744.39 [99,314.51, 104,250.28] | 21,187.75 [19,626.60, 22,746.69] |
| Extreme | Adaptive | -45.52 [-50.07, -41.61] | 243.91 [240.71, 247.09] | 81,250.11 [79,500.05, 83,104.45] | 22,189.24 [20,765.29, 23,596.60] |
| Extreme | Directional | -127.04 [-131.61, -123.12] | 185.78 [183.93, 187.57] | 89,491.53 [87,553.69, 91,556.46] | 22,377.26 [20,889.29, 23,839.19] |
| Extreme | Batch | -203.92 [-208.91, -199.62] | 64.78 [63.05, 66.52] | 89,356.44 [87,002.39, 91,792.59] | 21,218.50 [19,661.47, 22,782.16] |

### Oracle and flight ablations · Static fee

| Scenario | Oracle | LP rule | Shortfall (USD) | Secondary closures | Externally healthy closures | Exit probability |
|---|---|---|---|---|---|---|
| Crash | Spot | Fixed | 0.00 [0.00, 0.00] | 74.47 [72.74, 76.30] | 56.46 [54.24, 58.81] | 0.00 [0.00, 0.00] |
| Crash | Spot | Flight | 0.00 [0.00, 0.00] | 94.50 [90.21, 98.96] | 79.15 [73.85, 84.46] | 0.69 [0.60, 0.78] |
| Crash | TWAP5 | Fixed | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 2.05 [1.56, 2.60] | 0.00 [0.00, 0.00] |
| Crash | TWAP5 | Flight | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 3.33 [2.56, 4.18] | 0.69 [0.60, 0.78] |
| Crash | TWAP15 | Fixed | 0.06 [0.00, 0.19] | 0.00 [0.00, 0.00] | 0.70 [0.26, 1.30] | 0.00 [0.00, 0.00] |
| Crash | TWAP15 | Flight | 0.00 [0.00, 0.00] | 0.00 [0.00, 0.00] | 0.68 [0.25, 1.27] | 0.69 [0.60, 0.78] |
| Extreme | Spot | Fixed | 21,187.75 [19,626.60, 22,746.69] | 154.80 [150.03, 159.80] | 151.41 [146.51, 156.65] | 0.00 [0.00, 0.00] |
| Extreme | Spot | Flight | 17,307.17 [15,010.87, 19,552.63] | 202.11 [185.80, 219.13] | 199.29 [182.94, 216.54] | 1.00 [1.00, 1.00] |
| Extreme | TWAP5 | Fixed | 14,305.36 [13,604.55, 15,032.25] | 0.00 [0.00, 0.00] | 10.24 [8.50, 12.10] | 0.00 [0.00, 0.00] |
| Extreme | TWAP5 | Flight | 17,098.51 [16,256.71, 17,970.66] | 0.00 [0.00, 0.00] | 15.99 [13.50, 18.68] | 1.00 [1.00, 1.00] |
| Extreme | TWAP15 | Fixed | 21,508.53 [20,517.77, 22,481.99] | 0.00 [0.00, 0.00] | 0.52 [0.11, 1.10] | 0.00 [0.00, 0.00] |
| Extreme | TWAP15 | Flight | 22,457.35 [21,398.89, 23,480.13] | 0.00 [0.00, 0.00] | 0.47 [0.09, 1.01] | 1.00 [1.00, 1.00] |

### Matched policy contrasts · Extreme, spot, fixed LPs

| Treatment minus baseline | Endpoint | Mean difference [95% CI] | Holm p |
|---|---|---|---|
| Adaptive − Static | MEV (USD) | -20,494.28 [-21,822.92, -19,221.57] | 0.0006 |
| Adaptive − Static | Shortfall (USD) | 1,001.49 [230.43, 1,772.66] | 0.0702 |
| Directional − Static | MEV (USD) | -12,252.86 [-13,347.91, -11,201.32] | 0.0006 |
| Directional − Static | Shortfall (USD) | 1,189.51 [226.26, 2,126.09] | 0.0702 |
| Batch − Static | MEV (USD) | -12,387.95 [-12,672.03, -11,994.40] | 0.0006 |
| Batch − Static | Shortfall (USD) | 30.75 [-9.48, 97.34] | 0.9868 |
| Directional − Adaptive | MEV (USD) | 8,241.42 [7,488.84, 8,996.20] | 0.0006 |
| Directional − Adaptive | Shortfall (USD) | 188.03 [-736.71, 1,060.24] | 0.9868 |
| Batch − Adaptive | MEV (USD) | 8,106.34 [6,855.06, 9,404.33] | 0.0006 |
| Batch − Adaptive | Shortfall (USD) | -970.74 [-1,733.48, -204.56] | 0.0702 |
| Batch − Directional | MEV (USD) | -135.08 [-1,160.55, 923.34] | 0.8091 |
| Batch − Directional | Shortfall (USD) | -1,158.76 [-2,093.74, -191.23] | 0.0702 |

### Paired effect of enabling LP flight · Extreme

| Oracle | Policy | Shortfall change (USD) [95% CI] | Holm p |
|---|---|---|---|
| Spot | Static | -3,880.58 [-6,015.39, -1,830.25] | 0.0024 |
| Spot | Adaptive | -742.49 [-1,641.03, -27.66] | 0.1260 |
| Spot | Directional | -1,113.29 [-2,283.26, -116.12] | 0.0844 |
| Spot | Batch | -11,608.12 [-14,181.71, -9,011.27] | 0.0004 |
| TWAP5 | Static | 2,793.15 [2,583.24, 2,996.57] | 0.0004 |
| TWAP5 | Adaptive | 2,717.62 [2,556.50, 2,872.03] | 0.0004 |
| TWAP5 | Directional | 2,842.79 [2,652.69, 3,029.91] | 0.0004 |
| TWAP5 | Batch | 2,917.07 [2,680.24, 3,140.04] | 0.0004 |
| TWAP15 | Static | 948.82 [835.62, 1,057.39] | 0.0004 |
| TWAP15 | Adaptive | 1,204.93 [1,124.91, 1,283.63] | 0.0004 |
| TWAP15 | Directional | 1,105.27 [1,013.97, 1,190.52] | 0.0004 |
| TWAP15 | Batch | 638.49 [517.38, 761.69] | 0.0004 |

<!-- simulation -->

![Policy comparisons](reports/figures/welfare.svg)

![Oracle paths in the extreme shock](reports/figures/spiral.svg)

![Oracle and withdrawal effects](reports/figures/ablation.svg)

## Equilibrium interpretation and recommendation

At given depths and exogenous demand, a competitive arbitrageur's marginal profit vanishes at the fee boundary. Searcher competition can transfer gross rents to validators. LP participation requires expected fee income to cover LVR plus opportunity cost, and a trader with elastic demand trades only while surplus covers execution costs. Increasing the fee widens the no-trade region, reduces some adverse flow and can worsen immediacy. Batch crossing reduces AMM volume and therefore fee income. An LP exit response could amplify forced-sale impact. Endogenous entry, demand elasticity and a long-run fixed point are unidentified here.

**Fee choice.** With fixed depth and spot eligibility, Adaptive minimizes mean MEV in all three scenarios. In Extreme its reduction relative to Static is 20,494 USD (Holm p = 0.0006), while execution costs reach 244 bp and LP excess remains negative. The 1,001 USD increase in shortfall has a positive pointwise bootstrap interval but a Holm-adjusted p of 0.0702. The tests answer different multiplicity questions. At a 5% family threshold we cannot rank these two policies on shortfall. If mean LP excess must be nonnegative and mean trading costs below 110 bp in Jump and Crash, only Directional satisfies both constraints in these cells. No candidate meets the LP constraint under Extreme with fixed LPs and spot eligibility.

**Oracle choice.** For Static and fixed LPs in Extreme, a five-minute window cuts externally healthy closures from 151.41 to 10.24 per path. The paired mean shortfall change versus Spot is −6,882 USD [−8,143, −5,541], Holm p = 0.0003. Extending to 15 minutes nearly eliminates those closures but gives a shortfall change versus Spot of +321 USD [−1,085, +1,798], Holm p = 0.6821. Five minutes offers a compromise for this shock timing. Because the rule freezes eligibility, the comparison includes both smoothing and the absence of intraminute oracle updates.

**Flight changes the timing of risk.** In Crash under Static and Spot, mean secondary closures rise from 74.47 to 94.50 with flight, yet both arms realize zero losses. In Extreme, the same treatment raises secondary closures from 154.80 to 202.11 while lowering average shortfall by 3,881 USD. The archived paths show that an average of 241.96 accounts have already closed before minute 40 with flight versus 199.49 without it. Earlier sales reduce exposure to the discontinuity at the expense of earlier borrower exits. With frozen five-minute eligibility, enabling flight instead increases Extreme losses by 2,718–2,917 USD across policies. An evaluation focused solely on deficits would miss this distributional tradeoff.

The comparison is conditional on synthetic, inelastic demand, fixed initial leverage draws and immediate backstop execution. The scenarios share pilot seeds and do not constitute an out-of-sample validation. No empirical failure probabilities or population-level optimal fee are inferred.

## References

- Adams et al., *Uniswap v3 Core* (2021). https://uniswap.org/whitepaper-v3.pdf
- Milionis et al., *Automated Market Making and Loss-Versus-Rebalancing*. https://arxiv.org/abs/2208.06046
- Angeris et al., *Optimal Routing for Constant Function Market Makers*. https://arxiv.org/abs/2204.05238
- Budish, Cramton and Shim, *The High-Frequency Trading Arms Race* (2015). https://doi.org/10.1093/qje/qjv027
