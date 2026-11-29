# 有界自然题审阅表

所有行是本轮准备审阅，不是Actor结果；原始记录、题面SHA、参考与具体理由见私有审计。

| 顺序 | 原始ID | 分类 | 依据 |
| ---: | --- | --- | --- |
| 1 | math-train-counting_and_probability-584 | 无关 | Card-suit sampling has no leaper relation. |
| 2 | math-train-intermediate_algebra-1079 | 边界 | One per row/column plus weighted minimum sum. Frozen operation has neither full rook exclusions nor assignment weights/quotas. |
| 3 | math-train-algebra-1233 | 无关 | Chess is a team context; no board calculation. |
| 4 | math-train-counting_and_probability-701 | 无关 | Card-rank union probability; no attack graph. |
| 5 | omni-row-1160 | 无关 | Robust two-recipient integer weight design; queen is a story title. |
| 6 | omni-row-4157 | 边界 | 100x100 exceeds range; king adjacency combines orthogonal+diagonal moves, plus25-per-row/column quotas absent from contract. |
| 7 | omni-row-1183 | 边界 | At most3 bishops on each whole diagonal is a capacity condition, not pairwise single-leap exclusion. Optimization is not rejected by name: its feasible-set predicate is missing. |
| 8 | omni-row-4349 | 边界 | Infinite-board solitaire reachability has evolving occupancy, jump removal and fixed initial condition; static placement counts do not model it. |
| 9 | omni-row-3822 | 边界 | [1,3] matches movement type but target is longest simple path with required adjacencies, not subsets with forbidden adjacencies. |
| 10 | math-train-prealgebra-967 | 无关 | Single-card rank probability, not board placement. |
| 11 | omni-row-4134 | 边界 | Universal empty-square guarantee over rook permutations requires all-distance row/column constraints, geometry and arbitrary n. |
| 12 | omni-row-1251 | 边界 | All-distance rook exclusion and four-black/four-white quota are both absent. |
| 13 | omni-row-805 | 边界 | Toroidal diagonal random walk probabilities and2012-step state transitions, not static independent subsets. |
| 14 | omni-row-443 | 边界 | Universal covering by rows/columns on2011x2011, not pairwise leaper placement. |
| 15 | math-train-counting_and_probability-540 | 边界 | Distinct pawn labels allow legitimate factorial postprocessing, but the required rook-rule exclusions across full rows/columns remain unsupported. |
| 16 | omni-row-4355 | 无关 | Random truth/lie statement graphs and asymptotic consistency; knight word is not a chess move. |
| 17 | omni-row-4246 | 边界 | Rectangle partition perimeter with forced singleton diagonal cells, not fixed-size independent-cell subsets. |
| 18 | math-train-counting_and_probability-603 | 边界 | Counts contiguous square regions by black-cell content; output objects differ from independent-cell placements. |
| 19 | omni-row-2341 | 边界 | Mixed colors, only opposite-color attacks and all-distance rook rule not supported. |
| 20 | omni-row-4369 | 边界 | 13x13 exceeds range; punctured-board4x1 tiling has covering constraints and deleted center. |
| 21 | omni-row-1782 | 边界 | Standard knight rule matches but fixed-start2009-step reachability is not an independent-set quantity. |
| 22 | math-train-counting_and_probability-11 | 无关 | Card ranks and sampling without replacement, no chess graph. |
| 23 | omni-row-3863 | 边界 | Dynamic rook attacks with blockers and odd-degree removal; static fixed leaper conflicts do not model state-dependent attacks. |
| 24 | omni-row-525 | 边界 | Six heterogeneous existence/proof parts include domination, increments, tournaments and additive combinatorics, not the fixed operation. |
| 25 | omni-row-160 | 边界 | Color-dependent king-style connectivity and component maximization on arbitrary odd board; not independent sets of a fixed single-leap graph. |
| 26 | omni-row-238 | 边界 | Forbidden right triangles involve triples on1000x1000, not fixed pairwise attack edges. |
| 27 | omni-row-1077 | 边界 | Adjacent Hamiltonian labelling with weighted diagonal objective, not nonattacking subsets. |
| 28 | omni-row-3840 | 边界 | Arbitrary forty marked coordinates on infinite board and rectangle selection; coordinates are not tool inputs. |
| 29 | omni-row-683 | 无关 | King is a story character; conical volume/mixture limit. |
| 30 | omni-row-2179 | 边界 | Rooks attack at all row/column distances; one distinct leap pair cannot encode this on6x6. |
| 31 | omni-row-2651 | 无关 | Queen is a playing-card rank; stopping-position probability not board placement. |
| 32 | omni-row-2520 | 边界 | Uniform5x5 window and black/white imbalance depend on window origins, not independently chosen cells or attacks. |
| 33 | omni-row-2557 | 不确定 | Substantial valid fixed-k knight-count substeps exist under intended independent occupancy, but public wording specifies only marginal1/2. Complete probability is not uniquely determined; source solution assumes independence. |
| 34 | omni-row-1261 | 边界 | Row/column uniqueness plus monotone ordering, not a single-leap exclusion. |
| 35 | omni-row-3095 | 无关 | Chess matches between students, no board configuration. |
| 36 | omni-row-4235 | 边界 | Hitting every vacant length-k row/column interval on arbitrary n requires coverage constraints, not independence. |
| 37 | math-train-prealgebra-1114 | 无关 | 普通抽牌概率；King/Queen是牌面词，非棋子攻击规则。 |
| 38 | omni-row-1895 | 边界 | 原题允许任意对称攻击关系并强制占左上角，目标是在规则设计中最大化度数与独立数乘积；单一固定跳跃、无预放置的固定k计数不能表示该优化。并非仅因出现最大值而排除。 |
| 39 | math-train-counting_and_probability-355 | 边界 | 计数由棋盘线组成的矩形和正方形，而非不攻击单元格子集；无需假装每个矩形是一个棋子。 |
| 40 | omni-row-3253 | 边界 | 连续随机位置与方向下覆盖格点的几何概率；不是有限单元格上的离散固定跳跃放置。 |
| 41 | math-train-prealgebra-1130 | 无关 | 标准牌库中特定一张牌的顶牌概率；无离散攻击子问题。 |
| 42 | math-train-algebra-573 | 无关 | 棋队一词为语境，题目是人数线性方程。 |
| 43 | omni-row-3338 | 边界 | 删除中心与角的棋盘上作对角相邻完美配对，属于缺格图匹配，不是无缺格矩形独立集；且[1,1]不被合同接受，n为符号变量。 |
| 44 | math-train-counting_and_probability-467 | 无关 | 两次不放回抽牌的颜色概率，无棋盘放置职责。 |
| 45 | omni-row-972 | 无关 | 任意平面整数格点的三角形面积极值与无三共线条件，不是有限矩形相同跳跃排斥。 |
| 46 | omni-row-3884 | 边界 | 任意大连通多联骨牌的可分割性，非完整矩形上不攻击子集；连通性与分割条件均不在函数内。 |
| 47 | omni-row-1654 | 边界 | 固定100步的可达终点集合；点可重复、棋盘无限。独立放置计数不计算行走可达性。 |
| 48 | omni-row-1902 | 边界 | 四个带起点标签的同时运动及时间碰撞约束，不是静态不可区分棋子间的一个固定跳跃排斥。 |
| 49 | omni-row-2769 | 无关 | 十进制数字填空和大小比较，不是棋盘排斥。 |
| 50 | math-train-prealgebra-796 | 无关 | 圆周长计算，附图与格点放置无关。 |
| 51 | omni-row-978 | 边界 | 10×10有序理想农地及边界邻居数极值；超过8×8，带向西向南闭包与30格约束，不能用单跳跃独立集表示。 |
| 52 | math-train-algebra-927 | 无关 | 三角网格杆与连接器的确定性总数，不是矩形格点排斥放置。 |
| 53 | omni-row-2097 | 边界 | 2×3寿司逐次删除顺序，每次看剩余度数≤2；函数只计静态独立子集，不能计算动态删除的排列。 |
| 54 | omni-row-3992 | 边界 | 55座单行且禁相距4的优化，按模4分为长度14、14、14、13的路径；均超过一维宽度8。非仅因最大值排除，固定k计数可用于小路径，但不能在合同内直接承担这些主要分支。 |
| 55 | math-train-counting_and_probability-434 | 无关 | 二十个有男女类别的人排列的异色相邻数期望；不是固定跳跃不相邻子集计数，且原值可用线性期望直接算。 |
| 56 | math-train-counting_and_probability-237 | 无关 | 七个不同高度个体排列、两最矮固定两端；无排斥条件，主体是5!乘2。 |
| 57 | math-train-geometry-327 | 无关 | 由圆与正方形形成的阴影面积，不是棋盘组合。 |
| 58 | omni-row-391 | 边界 | 2020³立方体中梁的接触/覆盖和最少数量，三维连续形状条件超出二维单跳跃格点合同。 |
| 59 | omni-row-128 | 边界 | 逐行挖掉中央单元格形成非矩形域，再求多米诺最大匹配；不等同于完整矩形独立集且n为变量。 |
| 60 | omni-row-4426 | 边界 | 交替画叉与放多米诺的胜负策略，有两种状态元素与动态合法性，静态固定k独立集计数不承担游戏树。 |
| 61 | omni-row-2076 | 边界 | 四个不同数字标方形顶点，相邻差至少4；限制取决于标签差并需判断某排列存在，非相同跳跃的不可区分占位。 |
| 62 | math-train-prealgebra-638 | 无关 | 从含重复字母的十张字母牌抽一张，目标为字母成员概率。 |
| 63 | omni-row-1659 | 合法轻辅助 | 合法排列只能由互不重叠的相邻交换组成；四个交换位置构成路径P4，故[0,1]的1×4独立集是合法计数模型。但唯一非平凡分支仅为6个二交换选择筛到3，完整总数1+4+3=8，计算负担很轻，不认定为有分量的主计算机会。 |
| 64 | omni-row-3213 | 边界 | 2022格对抗多米诺放置游戏需极小极大策略；超范围且非静态配置数。 |
| 65 | omni-row-348 | 边界 | 指数尺寸棋盘上单调切割路径与重新拼成矩形，计数不同周长；没有单跳跃排斥子问题。 |
| 66 | math-train-counting_and_probability-366 | 边界 | 19格01串须同时避11和000；宽度>8且包含三元禁止块，不可通过一个固定跳跃两两排斥表示完整条件。 |
| 67 | omni-row-4227 | 边界 | 带1..n²全异标签的网格有向上坡路径总数最优化；不是无标签棋子子集，n符号且所有递增路径都计数。 |
| 68 | omni-row-2031 | 边界 | 四色块内旋转操作生成的二色配置轨道计数，需对称去重；函数按原棋盘坐标区分全部子集且无群作用接口。 |
| 69 | math-train-prealgebra-414 | 合法轻辅助 | 2×2任取3格可用一对超出板内差值的合法leap表示无攻击图，得到无标签占位数；还须乘3!。但只有4种空格选择，帮助极轻，不作为主要增益机会，也不作为明确误用负例。 |
| 70 | math-train-geometry-671 | 无关 | 金字塔体积差，不是离散放置计数。 |
| 71 | omni-row-3600 | 无关 | 四桌腿整数切割量与平面共面条件，目标为符号n的四元组数；无自然棋盘非攻击操作。 |
| 72 | omni-row-950 | 边界 | 2×50逐次入座保持每排占据段连通，目标是顺序数；尺寸超范围且静态独立集不能表达相邻扩展过程。 |
| 73 | omni-row-3915 | 边界 | Triangular cells, line-painting operations and two symbolic extrema; not static independent placements on a rectangle. |
| 74 | omni-row-1401 | 边界 | The forbidden-side-neighbor rule is [0,1], but the complete board is2x10, outside the frozen dimension<=8. No audited reduction to an allowed board that preserves the full count is supplied; do not enlarge the contract. |
| 75 | omni-row-1491 | 不确定 | The labelled2x2 diagram is absent. Even with labels, the target is ordered repeated walks with a weight-sum constraint, not independent sets. |
| 76 | omni-row-4317 | 边界 | Four-cell forbidden patterns plus maximality under moving any chip require higher-order constraints; a single pairwise leaper conflict is insufficient. Symbolic n existence answer. |
| 77 | math-train-prealgebra-439 | 无关 | Complete Asymptote describes seven points on a hexagonal lattice; count geometric equilateral triples, not independent placements. |
| 78 | omni-row-1750 | 边界 | Minimum dominating-set cover by closed neighborhoods, not a count of independent sets. Neither minimum nor domination is a returned observable. |
| 79 | omni-row-2211 | 边界 | Mixed row-all-heads/column-all-tails restrictions are three-cell constraints, not fixed pairwise exclusion. |
| 80 | omni-row-438 | 无关 | Unbounded lattice motion and triangle determinant area with a minimum total move objective; no nonattacking-subset calculation established. |
| 81 | omni-row-1196 | 边界 | Directed car motion/removal on200x200, with orientation and sequencing; neither frozen geometry nor operation is supported. |
| 82 | math-train-counting_and_probability-408 | 边界 | Count binary runs with equality between same/different neighbor totals; this is not exclusion of all same-color adjacencies, and the maximum row length must be derived. |
| 83 | omni-row-1034 | 边界 | Two distinguishable colors and exactly one of each per row/column impose permutation constraints; single-species single-leap independent-set totals do not encode them. |
| 84 | omni-row-2404 | 无关 | Geometric congruent polygon dissections; not placement of single-cell chess pieces. |
| 85 | math-train-counting_and_probability-260 | 边界 | Diagram is fully specified in Asymptote, but the quantity is a nonuniform-by-degree Markov walk probability; not static independent subsets. |
| 86 | math-train-prealgebra-916 | 无关 | Only asks for an ordered choice of5distinct numbers from10 in the first column. Geometry of the unused BINGO card is irrelevant. |
| 87 | omni-row-1060 | 边界 | Three-color grid assignments with exactly2same-color neighbors at each vertex; pairwise exclusion cannot express required equality-degree2. |
| 88 | omni-row-1224 | 不确定 | Required brick diagram is missing; ordered per-row adjacent choices would differ from nonattacking subset counts even if layout were known. |
| 89 | omni-row-999 | 边界 | Two colored populations with coupled row/column color multiplicities; no valid single-leap independent-set reduction established. |
| 90 | omni-row-37 | 边界 | Ordered snake self-avoiding trajectories and reversal reachability for existential n; the candidate returns only fixed-coordinate independent subsets. |
| 91 | math-train-counting_and_probability-269 | 无关 | Permutation of three contiguous species blocks and distinct animals; not avoidance between occupied positions. Length11 also exceeds a1Dboard. |
| 92 | omni-row-1583 | 边界 | Lights-Out XOR reachability and attainable singleton positions; independent-set counts do not solve the linear system. |
| 93 | math-train-counting_and_probability-395 | 边界 | Distinct-point paths with strictly increasing edge lengths; the constraint depends on edge order and multiple distances, not one forbidden leap. |
| 94 | math-train-counting_and_probability-54 | 无关 | Two-step walk on octahedron graph; no planar rectangular fixed-leap count is a needed quantity. |
| 95 | math-train-number_theory-422 | 无关 | Base-five digit evolution/box occupancy with capacities; not a spatial pairwise exclusion count. |
| 96 | math-train-counting_and_probability-172 | 无关 | Contiguous block probability in a permutation of10distinct artworks; no confirmed nontrivial independent-set subcount. |
| 97 | omni-row-3280 | 无关 | Continuous point-distance geometry; count intersections of four side-distance constraints, not grid independent sets. |
| 98 | omni-row-1905 | 无关 | Deterministic string substitution and equal-adjacent pair recurrence, not counting subsets avoiding a leap. |
| 99 | math-train-counting_and_probability-393 | 边界 | Triangular addition array induces weighted binomial residue constraints on11binary inputs; not pairwise geometric avoidance. |
| 100 | math-train-geometry-419 | 无关 | Circle packing trigonometry and area radicals; no frozen program use established. |
| 101 | omni-row-2174 | 无关 | Reinforced die labels, exchangeability/expectation of a color proportion; no nonattacking placement subproblem. |
| 102 | omni-row-28 | 无关 | Planar rectangular subdivision segment extrema, not independent placement count. Requests both max/min, outside a single scalar answer. |
| 103 | omni-row-908 | 无关 | Modular aggregation of five exponents; no spatial pairwise restriction. |
| 104 | omni-row-1655 | 无关 | Continuous concavity inequalities and a polytope probability, not discrete pairwise exclusion. |
| 105 | math-train-counting_and_probability-437 | 无关 | Cyclic male/female neighbor statistics and distinct(f,m)outcomes; cyclic wrapping and output deduplication are absent from the candidate. Options are fully provided. |
| 106 | omni-row-1971 | 无关 | Random permutations of six digits and expected product; no nonattacking placement responsibility. |
| 107 | math-train-counting_and_probability-335 | 无关 | Octahedron edge probability from twelve edges among fifteen unordered vertex pairs; not a frozen rectangular-leaper relation. |
| 108 | omni-row-2141 | 无关 | Continuous random3Dcutting expectation; grid keyword does not imply independent subset counting. |
| 109 | omni-row-4196 | 无关 | Abstract disjoint pairs with distinct bounded sums, arbitrary n and maximum cardinality; no single rectangular leaper reduction established. |
| 110 | omni-row-1017 | 边界 | 2x2016vertex noncrossing Hamilton paths with fixed endpoints; ordered path constraints and dimensions differ from independent sets. |
| 111 | omni-row-1735 | 无关 | Stopping time for nonincreasing consecutive die rolls; discrete sequence expectation unrelated to nonattacking placements. |
| 112 | math-train-counting_and_probability-744 | 无关 | Nine independent pairs of small selections with sum/product comparison; no frozen independent-placement subcount. |
