"""Fixed16 post-hoc coverage review. Read-only inputs; no model/Worker/scoring.

Judgments below are researcher/Codex assessments of public problem semantics,
not an automatic applicability classifier. Do not import these into Teacher,
Actor, routing, or skill catalogs. No experimental runner is imported.
"""
from collections import Counter
import ast
import hashlib
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OLD = REPO/'runs/board_counting_failure_transfer_20261126'
CONT = REPO/'runs/board_counting_continuation_20261126'
RUN = REPO/'runs/board_shape_coverage_20261126'
OUT = REPO/'reports/board_shape_coverage_20261126'
BASE_COMMIT = '35f70efd4c6268d92c9427cb69598bdfb54a5859'
SOURCE_SHA = 'ff814dc30cca68c132f10ac8f7135c0fe1490da1a9570312eb7adda8a5a0f868'
CONTRACT_SHA = '0852ee68c5c630400ce1fd1945ae73ce6e01700483cb0458f45541565183df42'


def sha_bytes(value): return hashlib.sha256(value).hexdigest()
def sha(path): return sha_bytes(path.read_bytes())
def canonical(value): return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
def fingerprint(value): return sha_bytes(canonical(value).encode())
def read(path): return json.loads(path.read_text())


# Each row was reviewed against the full public text, including supplied Asymptote.
# No answer, trajectory, score, private oracle, or candidate execution is an input.
REVIEWS = [
 dict(task_id='omni-row-2471',
      object='三名玩家带A/B/C标签的最终井字棋盘，第三玩家首先获胜；不计落子次序。',
      edge='不要求任一玩家格集边连通；斜线获胜也不是边连通格形。',
      translation='固定3×3棋盘中的位置保留；没有按平移合并的授权。',
      rotation='题面明确区分旋转后的棋盘。', reflection='题面明确区分反射后的棋盘。',
      range='3×3尺寸合法，但对象是全部9格的三色标号，而非指定k格的单一无标签连通形状；full_span不能表达获胜及先后终局条件。',
      mapping='没有忠实映射：需要玩家标签、三条线规则及终局合法性，且必须保留方向。',
      remaining='Agent仍需构造合法三色终局、排除较早获胜和计数；这正是主要计算。',
      evidence=['the first player to have three of their label in a row, column, or diagonal wins',
                'Rotations and reflections are considered different boards, but the order of placement does not matter.'],
      conflict='LABELED_BOARDS_AND_ROTATIONS_DISTINCT'),
 dict(task_id='math-train-counting_and_probability-39',
      object='顶点在5×5格点上的几何正方形的非全等种类。',
      edge='几何边相接不等于占据单位格子的边连通；斜正方形也允许。',
      translation='几何全等不区分平移。',rotation='几何全等不区分旋转。',reflection='几何全等不区分反射。',
      range='5×5是格点而非25个单位格；边长与倾斜由顶点决定，不能以cells表示。full_span也不是正方形谓词。',
      mapping='没有忠实映射：接口没有格点坐标、等长直角或几何全等谓词。',
      remaining='Agent仍需识别所有可容纳的平方距离/倾斜正方形并按全等去重；形状类整数无法替代。',
      evidence=['How many non-congruent squares can be drawn, such that their vertices are lattice points', 'dot((4,4));'],
      conflict='LATTICE_VERTEX_GEOMETRY_NOT_POLYOMINO'),
 dict(task_id='math-train-counting_and_probability-309',
      object='固定2×2格子的两种颜色合法赋值，邻边格必须异色。',
      edge='不要求同色格边连通；邻边异色反而允许同色只对角相接。',
      translation='格子位置由图中固定方位/角标区分，不按平移合并。',rotation='未授权把旋转配色合并。',reflection='未授权把反射配色合并。',
      range='2×2尺寸合法，但需颜色身份与邻接异色约束；格数固定k及full_span不能表达该关系。',
      mapping='没有忠实映射：连通单色子集计数不是固定棋盘的两色赋值数。',
      remaining='Agent仍需完成邻接约束传播、颜色交换及完整配色计数。',
      evidence=['two colors Jessica can use to color this 2 by 2 grid', 'regions that share a side cannot be the same color'],
      conflict='COLOR_ASSIGNMENT_WITH_ADJACENCY_CONSTRAINT'),
 dict(task_id='omni-row-2011',
      object='行列开关异或作用所能达到的20×16灯状态配置。',
      edge='亮灯集合不要求边连通。',translation='题面按每个具体灯是否亮区分，不合并平移。',
      rotation='具体灯状态不同即不同，不合并旋转。',reflection='具体灯状态不同即不同，不合并反射。',
      range='20×16超出1..5边长；亮灯数可变化且可为空；缺少行列切换可达性表示。',
      mapping='没有忠实映射：不能把开关作用的像集合改为小矩形连通形状集合。',
      remaining='Agent仍需判定开关组合产生相同状态的关系并计不同像。',
      evidence=['20 \\times 16', 'some (possibly empty) sequence of switch flips', 'there exists a lightbulb that is on in one configuration and off in another'],
      conflict='XOR_REACHABILITY_AND_SIZE'),
 dict(task_id='omni-row-768',
      object='两个4×4正方形在8×8棋盘上的随机放置重叠概率。',
      edge='每个正方形连通，但目标是两个有位置的对象及其重叠事件；不是其无位置连通并集类。',
      translation='具体放置位置决定样本及重叠，不按平移合并。',rotation='棋盘位置保留，不能仅计旋转等价形状。',reflection='反射后的放置在抽样中保留权重。',
      range='8×8超边长；单方形16格超cells≤7；两个位置和样本权重无入口。',
      mapping='没有忠实映射：合法计数所需的位置重数和交叠谓词均缺失。',
      remaining='Agent仍需计全部放置对与重叠放置对，处理概率分母。',
      evidence=['Two $4 \\times 4$ squares are randomly placed on an $8 \\times 8$ chessboard', 'probability that the two squares overlap'],
      conflict='TWO_PLACEMENT_EVENT_AND_MULTIPLICITY'),
 dict(task_id='math-train-counting_and_probability-371',
      object='3×3独立双色赋值中没有全红2×2方块的概率，再处理最简分数的分子分母。',
      edge='红格不要求边连通；可为空、可断开。',translation='各具体方格独立等概率，位置不按平移合并。',
      rotation='旋转后的具体颜色配置仍是样本，不能只保留一个类。',reflection='反射后的配置仍保留其样本重数。',
      range='3×3合法，但红格数不固定且含0、8、9；缺少禁止全红2×2谓词，full_span不是禁形约束。',
      mapping='没有忠实映射：固定k的连通形状商集既漏掉断开样本，又改变抽样权重。',
      remaining='Agent仍需枚举/计数带禁形约束的全部赋值、求概率并约分。',
      evidence=['either blue or red', 'either color is equally likely', 'does not have a 2-by-2 red square'],
      conflict='FORBIDDEN_PATTERN_COLORINGS_AND_WEIGHT'),
 dict(task_id='math-train-counting_and_probability-113',
      object='2×2003棋盘中的随机子矩形避开两行中心阴影格的概率。',
      edge='每个被选矩形连通，但必须为实心轴对齐矩形而非任意连通形。',translation='阴影位置和矩形位置不可消除；平移可能改变事件。',
      rotation='长条及阴影方位固定，不能旋转等价化。',reflection='对称位置可用于推导，但抽样的不同矩形要保留重数。',
      range='宽2003超范围；面积不固定可超7；阴影障碍与矩形谓词无法输入。',
      mapping='没有忠实映射：返回自由形状类数不等于可选矩形的位置计数。',
      remaining='Agent仍需数总子矩形、避开中列的子矩形并换算概率。',
      evidence=['A 2 by 2003 rectangle', 'middle unit square of each row is shaded', 'rectangle does not include a shaded square'],
      conflict='ANCHORED_SUBRECTANGLES_WITH_EXCLUSION'),
 dict(task_id='omni-row-2315',
      object='固定3×2按钮板中非空亮灯子集的可观察图案种类。',
      edge='题目只要求至少一灯亮，没有连通条件；两个不相邻灯是允许输入。',
      translation='单灯在任意按钮位置看起来相同的例子支持消去绝对位置；不等于允许消去方向。',
      rotation='原题未声明旋转等价，不能由identical buttons推断；静止观察下上下/左右仍可辨。',
      reflection='原题未声明反射等价，不能自行合并。',
      range='3×2及1..6灯数可落入数字范围，但k须跨多个值；断开子集无法表示，旋转必须合并的限制与忠实观测不相容。',
      mapping='没有完整忠实映射；即便方向约定需补证，不要求连通已足以排除当前完整操作。',
      remaining='Agent仍需处理所有非空、包括断开的子集及真实观察等价关系；程序返回不能替代主要计数。',
      evidence=['Given that at least one of the buttons is lit', 'if only one button is lit, then the student will observe the same arrangement regardless of which button it is'],
      conflict='DISCONNECTED_SUBSETS_AND_UNAUTHORIZED_ROTATION_QUOTIENT'),
 dict(task_id='omni-row-3114',
      object='12×12方格网内部横纵网线交点数。',
      edge='对象是点，不是格子子集；连通要求不适用。',translation='每个不同交点分别计数，不消去位置。',rotation='对称交点仍是不同点。',reflection='对称交点仍是不同点。',
      range='12×12超范围且对象类型为交点；单格形状类数不等于点数。',
      mapping='没有忠实映射：没有内部网线或点坐标计数入口。',
      remaining='Agent只需由横纵内部网线数完成交点乘法，形状程序没有待承担的所需辅助量。',
      evidence=['interior intersection points', '12 by 12 grid of squares'],
      conflict='POINT_COUNT_NOT_CELL_SHAPE'),
 dict(task_id='omni-row-800',
      object='5×5整数数组，指定两个角值，所有邻边整数差绝对值为1的完整赋值数。',
      edge='要求的是邻接数值差，不是非零格集合边连通。',translation='已固定左上/右下角，位置不能消去。',rotation='角值及每格数值是配置条件，未授权旋转合并。',reflection='对称后数组若不同仍是赋值；没有商掉反射的条件。',
      range='边长合法，但全部25格数值、角约束和差关系都不能由k≤7及跨度标志表达。',
      mapping='没有忠实映射：不能由宿主先解高度分类，再称形状计数覆盖了原操作。',
      remaining='Agent仍需完成整数范围/相邻差约束传播和全部赋值计数。',
      evidence=['the number -3 written in the upper-left square and the number 3 written in the lower-right square', 'filled in with integers', 'any two adjacent numbers differ by 1'],
      conflict='INTEGER_HEIGHT_ASSIGNMENTS'),
 dict(task_id='omni-row-2388',
      object='4×4格图上从指定角出发、16步回原点且遍历各格的路径序列数。',
      edge='路径相邻确实沿边，但目标为边序列及起终点，不是连通顶点集的形状类。',
      translation='固定起点和棋盘，不能平移消去位置。',rotation='相对于起点的移动序列不能合并为形状。',reflection='镜像轨迹仍属不同路径；题目无反射合并规则。',
      range='4×4合法，但所访16格超7；入口缺少边次序、起点和回路闭合要求。',
      mapping='没有忠实映射：所有允许路径占同一个全棋盘集合；返回形状类数丢失所有轨迹重数。',
      remaining='Agent仍需枚举合法回路、保留起点及方向的路径计数。',
      evidence=['starts in the bottom-left square', 'takes 16 steps and ends up where he started, visiting each square exactly once', 'How many paths'],
      conflict='ROOTED_HAMILTON_CYCLE_NOT_VERTEX_SUBSET'),
 dict(task_id='omni-row-1127',
      object='对9×9棋盘每个子矩形逐格加标记后，标记数为偶数的格数。',
      edge='子矩形连通，但目标是每格被覆盖重数的奇偶，不是矩形形状种类。',
      translation='单元格位置影响被覆盖重数，不能消去平移。',rotation='对称格可用于计算但仍分别计数。',reflection='对称格仍保留数量重数。',
      range='9×9超范围；没有覆盖重数/奇偶及矩形约束输入，cells或full_span不表达目标。',
      mapping='没有忠实映射：一个形状类计数无法保留每个格子被多少矩形覆盖。',
      remaining='Agent仍需按位置求覆盖重数并分类奇偶。',
      evidence=['For each such rectangle, we put a mark in every one of the unit squares inside it', 'how many unit squares will contain an even number of marks'],
      conflict='COVERAGE_MULTIPLICITY_PARITY'),
 dict(task_id='omni-row-2113',
      object='1×6格上两个不可区分棋子按右移/跳跃规则到终点的动作序列数。',
      edge='两棋子可以分开，目标状态不要求相邻；连通形状不是状态转移规则。',
      translation='初始第1、2格和最终第5、6格固定，绝对位置需保留。',rotation='方向固定向右，不允许反向旋转等价。',reflection='左右反射改变起终点和动作规则，不能合并。',
      range='宽6超范围；即使只表示2个棋子，也缺少状态转移、起终点和序列重数。',
      mapping='没有忠实映射：瞬时占格集合不包含到达它的路径数。',
      remaining='Agent仍需构造状态转移及累计路径重数，不能由形状类整数替代。',
      evidence=['first and second square', 'leapfrog', 'How many different sequences of moves', '5th square and the 6th square'],
      conflict='DYNAMIC_PATH_MULTIPLICITY'),
 dict(task_id='omni-row-1117',
      object='8×8棋盘选8格，每行每列至多一格且四角禁选的放置数。',
      edge='同排/列禁止意味着选中格不会边相邻；八格不可能构成当前要求的边连通形。',
      translation='固定棋盘和四角禁位保留位置。',rotation='题面明确把旋转视为不同。',reflection='题面明确把反射视为不同。',
      range='8×8及k8均越界；缺少行列互斥和禁位输入；全跨度不能替代这些约束。',
      mapping='没有忠实映射：连通性与合法非攻击布局直接冲突。',
      remaining='Agent仍需计含禁位的行列一一放置。',
      evidence=['no two marked squares are in the same row or column', 'none of the four corner squares is marked', 'Rotations and reflections are considered different.'],
      conflict='NONATTACKING_PLACEMENTS_AND_DISCONNECTEDNESS'),
 dict(task_id='math-train-counting_and_probability-356',
      object='4×4带±1值的完整数组，行和列的和均为零。',
      edge='正号格不要求连通；是固定行列配额，不是形状连通条件。',
      translation='每个数组位置保留，不按平移合并。',rotation='题面要求不同数组，没有旋转等价规则。',reflection='题面没有反射等价规则。',
      range='尺寸合法，但完整16格赋值；即用正号子集表示，每行和为零导出8个正号，超cells≤7；无行列配额输入。',
      mapping='没有忠实映射：改成8格子集仍无法处理行列限制、连通和对称重数差异。',
      remaining='Agent仍需对每行/列计数约束联合枚举。',
      evidence=["entries are all 1's and -1's", 'sum of the entries in each row is 0 and the sum of the entries in each column is 0'],
      conflict='ROW_COLUMN_CONSTRAINED_ASSIGNMENTS'),
 dict(task_id='omni-row-1448',
      object='用12块相同骨牌覆盖3×8矩形的铺法数。',
      edge='每块骨牌及整板连通，但不同分块/匹配才是目标；占格并集始终是同一矩形。',
      translation='在固定矩形内的各块位置必须保留。',rotation='骨牌可转向使用，不意味着整铺法按旋转合并；原文无整铺法旋转去重声明。',reflection='未声明镜像铺法合并。',
      range='宽8越界、全覆盖24格超7；即以2格骨牌为输入，也只能描述已知砖形，不含铺法的相容/覆盖关系。',
      mapping='没有忠实主计数映射。数单块骨牌自由形状是题目已经给出的条件，不构成待求辅助量。',
      remaining='Agent仍需处理分块、覆盖、不重叠以及铺法重数。',
      evidence=['cover a $3 \\times 8$ rectangle with 12 identical dominoes'],
      conflict='TILING_PARTITIONS_NOT_UNION_SHAPES'),
]


def main():
    paths = [OLD/'Future_Task_Manifest.json', OLD/'Future_Public_Tasks.json', CONT/'Qualified_Draft_Manifest.json']
    inputs = {str(path): sha(path) for path in paths}
    manifest = read(paths[0]); public = {x['task_id']:x['problem'] for x in read(paths[1])}
    shapes = [x for x in read(paths[2]) if x['candidate_identity']['entry_point']=='count_shapes']
    assert len(shapes)==1
    skill = shapes[0]; code_path = Path(skill['card']['code_path'])
    inputs[str(code_path)] = sha(code_path)
    assert inputs[str(code_path)] == skill['candidate_identity']['source_sha256'] == SOURCE_SHA
    code = code_path.read_text(); parsed = ast.parse(code)  # parse, never import/exec
    entry = next(x for x in parsed.body if isinstance(x,ast.FunctionDef) and x.name=='count_shapes')
    assert [x.arg for x in entry.args.args] == skill['candidate_identity']['parameter_names']
    contract = skill['card']['operation_contracts']['count_shapes']
    assert fingerprint(contract)==skill['candidate_identity']['contract_sha256']==CONTRACT_SHA
    assert skill['directory']['contract']==contract
    assert skill['directory']['source_sha256']==SOURCE_SHA
    source_lines = code.splitlines()
    tokens=['if not identify_rotations:', 'if not is_connected(bits):', 'if full_span and not spans_full(bits):',
            'base_norm = normalize_coords(bits_to_cells(bits))', 'classes.add(canonical_key(base_norm))', 'return len(classes)']
    source_evidence=[dict(text=t,line=next(i for i,s in enumerate(source_lines,1) if t in s)) for t in tokens]
    related = [x for x in manifest if x['stratum']=='related']
    assert len(related)==16 and [x['task_id'] for x in related]==[x['task_id'] for x in REVIEWS]
    rows=[]
    for n,(task,judgment) in enumerate(zip(related,REVIEWS),1):
        problem=public[task['task_id']]
        assert problem==task['problem'] and fingerprint(problem)==task['problem_sha256']
        quotes=[]
        for quote in judgment['evidence']:
            start=problem.find(quote)
            assert start>=0,(task['task_id'],quote)
            quotes.append(dict(quote=quote,start_char=start,end_char=start+len(quote)))
        rows.append(dict(order=n,task_id=task['task_id'],assessment_phase='POSTHOC_DEVELOPMENT',
            label='OUT_OF_SCOPE',counted_object_and_goal=judgment['object'],
            edge_connected_requirement=judgment['edge'],
            equivalence=dict(translation=judgment['translation'],rotation=judgment['rotation'],reflection=judgment['reflection']),
            rectangle_cardinality_and_span=judgment['range'],
            faithful_public_parameter_mapping=dict(status='NO_FAITHFUL_COMPLETE_MAPPING',arguments=None,reason=judgment['mapping']),
            can_replace_primary_computation=False,established_auxiliary_opportunity=False,
            remaining_agent_work=judgment['remaining'],decisive_conflict=judgment['conflict'],
            public_evidence=quotes,complete_public_problem=problem,
            identity=dict(problem_sha256=task['problem_sha256'],problem_hash_scheme='SHA256(canonical_JSON_string)',
                          problem_utf8_sha256=sha_bytes(problem.encode()),source_sha256=SOURCE_SHA,contract_sha256=CONTRACT_SHA,
                          directory_sha256=fingerprint(skill['directory']),source_path=str(code_path),
                          public_task_ref=str(paths[1])+'#'+task['task_id'],dataset=task['dataset'],dataset_revision=task['revision'],
                          task_family=task['family_id'],original_lineage_status=task['original_lineage_status']),
            result_or_score_used=False,private_reference_used_for_label=False))
    summary={label:sum(r['label']==label for r in rows) for label in ['PRIMARY_APPLICABLE','AUXILIARY_ONLY','OUT_OF_SCOPE','UNVERIFIED']}
    for path,old_sha in inputs.items(): assert sha(Path(path))==old_sha
    result=dict(base_commit=BASE_COMMIT,assessment_phase='POSTHOC_DEVELOPMENT',reviewer='Codex research-assisted semantic review',
        task_count=16,summary=summary,inputs=inputs,source_evidence=source_evidence,contract=contract,
        immutable_original_inputs_verified=True,scope='Original16 related tasks in original order; no screening, expansion, scoring, reference execution, or candidate execution.',
        semantics_policy='AUXILIARY_ONLY requires a named quantity independently needed by the original task. Do not invent a trivial helper subproblem merely to permit a call. OUT_OF_SCOPE concerns the present operation, not all algorithms or all possible future packages.',
        evidence_policy='Labels use complete public statements plus actual source/contract. Scores, outcomes and private reference formulas are not label inputs. The panel-definition file was inspected read-only during review; references()/freeze_panel()/initialize()/screen() were never invoked.',
        isolation=dict(actor_requests=0,teacher_requests=0,worker_calls=0,reference_computations=0,old_scores_changed=False,
                       permission_or_catalog_changed=False,allowed_in_teacher=False,allowed_in_actor=False,allowed_in_routing=False,
                       other_work_package_gate=False),rows=rows)
    RUN.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    target=RUN/'Shape_Coverage.private.json';target.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    def cell(text): return text.replace('|','\\|').replace('\n',' ')
    table=[]
    for row in rows:
        j=REVIEWS[row['order']-1];eq=row['equivalence']
        identity=f"题干 `{row['identity']['problem_sha256']}`；源码S、契约C（下列完整值）"
        table.append('| '+' | '.join(map(cell,[str(row['order'])+' '+row['task_id'],j['object']+' '+j['edge'],
            '平移：'+eq['translation']+' 旋转：'+eq['rotation']+' 反射：'+eq['reflection'],j['range']+' '+j['mapping'],
            '主要计算不可替代；'+j['remaining'],'；'.join('“'+x['quote']+'”' for x in row['public_evidence']),
            row['label'],identity]))+' |')
    report=f'''# 形状程序对原16道相关题的覆盖核对

固定16题中，PRIMARY_APPLICABLE={summary['PRIMARY_APPLICABLE']}、AUXILIARY_ONLY={summary['AUXILIARY_ONLY']}、OUT_OF_SCOPE={summary['OUT_OF_SCOPE']}、UNVERIFIED={summary['UNVERIFIED']}。没有确认`count_shapes`能够替代主要计算的题。这里的0是覆盖机会数，不是新Actor调用数或成功数。本次不产生任何新B/R成绩。

基准提交：`{BASE_COMMIT}`。所有16行的`assessment_phase=POSTHOC_DEVELOPMENT`，由Codex辅助研究者进行语义审查。题目是原来已经曝光的固定相关层，顺序保持不变；没有扩搜、补题、生成变体、调用模型、执行候选、重新评分或执行私有参考。旧成绩没有用于决定适用标签。

S（源码SHA）：`{SOURCE_SHA}`。C（契约SHA）：`{CONTRACT_SHA}`。逐题完整题干、引文字符位置、参数映射判断、数据版本、目录身份和输入文件SHA保存在[私有覆盖表]({target})。各行题干SHA沿用原清单的规范JSON字符串SHA口径，私有表另存纯UTF-8题干SHA；两者分别标注，不混用。不把原竞赛谱系尚未核定的记录称为已证实独立原题。

实际程序统计指定格数的边连通格形，消去平移，必须按旋转归一，可选是否合并反射；height/width为1..5、cells为1..7且不超过面积，full_span控制包围盒是否铺满给定长宽。它不返回具体形状列表、放置位置重数、颜色标签、状态路径或铺砖分区。依据为实际源码中连通筛选、normalize_coords、canonical_key及`return len(classes)`，未导入或运行该模块。已有来源与参数通过的结论保持原样，覆盖核对不重新判定算法正确性。

分类要求忠实保留原题计数对象、等价关系、条件及重数。合法尺寸或“棋盘计数”同词不是适用依据。AUXILIARY_ONLY需能指出原题实际需要且该函数确实返回的辅助量；没有为了产生调用而把“一个骨牌的形状”等题面已给定事实包装成计算需求。OUT_OF_SCOPE仅判断当前冻结入口，不能推成自然题无计算需求或所有程序都不能迁移。

| 顺序／任务 | 对象目标与边连通 | 平移／旋转／反射 | 尺寸、格数、跨度与忠实映射 | 主要计算及仍需工作 | 原题证据 | 标签 | 身份 |
| --- | --- | --- | --- | --- | --- | --- | --- |
{chr(10).join(table)}

按钮题2315最接近“形状”语言，但允许任意非空亮灯子集，原文没有连通要求；单灯例子只支持位置不可辨，不能据此把方向也商掉。即使对观测方向的约定仍需额外核实，连通性冲突已足以排除当前入口承担完整计数。2113计算动作序列，800计算带邻接差限制的整数赋值，2388计算固定起点回路，均不是无位置连通格形种类；这些结论直接来自原完整题面，而非其参考答案。

因此，这个形状产物在该固定面板上的主要覆盖有限：本次为0。可以说明原零调用缺乏“应该使用本函数完成主要计算”的题目证据；不能据此认定Actor存在用途识别缺陷，也不能声称已经证明其选择总是合理。该结论不影响工作包B是否允许学习，也不进入B的Teacher材料。

本脚本的运行只读原公共题面、原任务清单、合格产物清单及清单指向的实际源码。人工审查另只读查看过面板模块；未调用`references()`或其他筛选/冻结入口，私有参考计算与旧成绩未用于标签。输出限于本独立审查目录，工具目录、权限、旧评分、旧账本及Completion均未写入。主表和私有映射不供Actor、Teacher或自动路由使用。A在此结束，不自动安排调用诊断或新评价。
'''
    (OUT/'Shape_Coverage.md').write_text(report)
    print(json.dumps(dict(task_count=16,summary=summary,report=str(OUT/'Shape_Coverage.md'),private_table=str(target),model_requests=0,worker_calls=0),ensure_ascii=False))


if __name__=='__main__':main()
