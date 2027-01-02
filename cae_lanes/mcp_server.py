# -*- coding: utf-8 -*-
"""
cae-lanes-mcp: cae-lanes 的 MCP 壳（stdio，纯标准库，零依赖）(stdio, 纯标准库, 零依赖)
命令工具保留原调度方式。nastran_model 仅在 execute=true 时同步调用本机求解器。

tools:
  comsol_k          波数(正分支)计算
  comsol_read_csv   解析 Data export csv, 逐频统计
  comsol_solve_cmd  生成 quest_run 命令(经 CLI, 重活不在此执行)
  comsol_eval_snippet  生成取数 Java 段(EvalGlobal+stdout, 手册 §8.2 唯一可用路径)
  comsol_eig        黏热特征值 → f/衰减/Q(§8.6 口径)
  comsol_health     取数前自检(§10.4 六条, A==1 病态/负 S11/频点数/单元数档位/OOM)
  abaqus_check      py2.7 静态检查(flush=/非 ASCII print)
  abaqus_disk       运行根磁盘护栏
  abaqus_cmd        四段式命令构建(gen/run/extract/analyze)
  nastran_cmd       生成 MSC Nastran 求解命令(只造命令, 重活交任务队列)
  nastran_check     判 f06 文本(FATAL 优先; 无 FATAL+END OF JOB 才 ok)
  nastran_op2       读 OP2 位移/应力(pyNastran)
  nastran_gif       BDF+HDF5 → 单阶振型、瞬态或静态变形 GIF
  judge_log         按日志文本判定(rc 不可信纪律)
  mesh_refine       PanaPara 并行四面体网格细化(plan/run/convert, 2026-10-25)
  mesh_check        .inp 节点/单元计数与 ×8^n 核对
  cad_build         参数化 CAD 建模(build123d: ABH管/穿孔板/法兰管→STP, 2026-11-11)
"""
import json
import os
import sys
try:
    from . import config as _cfg
except ImportError:
    import config as _cfg
WS_FALLBACK = _cfg.ABAQUS_WS_ROOT or '.'
if __package__:
    from .nastran_workflow import HELP as MODEL_HELP
else:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from cae_lanes.nastran_workflow import HELP as MODEL_HELP

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    sys.stdin.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

PROTOCOL = '2024-11-05'
if __package__:
    from . import __version__ as _CAE_VERSION
else:
    _CAE_VERSION = "0.9.0"
SERVER_INFO = {'name': 'cae-lanes', 'version': _CAE_VERSION}

TOOLS = [{'name': 'cad_build',
  'description': '参数化 CAD 建模（build123d）：一次调用生成一个完整 STP 零件。模板：abh_duct=幂律变截面管（ABH '
                 '声学黑洞轮廓，实心；L/r_start/r_end/exponent/n_sections）、plate_holes=穿孔板方阵（w/h/t/hole_d/nx/ny/margin）、flange_duct=法兰直管（L/d_main/d_flange/t_flange）。单位：米。需要可选依赖：pip '
                 'install "cae-lanes[cad]"。',
  'inputSchema': {'type': 'object',
                  'properties': {'template': {'type': 'string',
                                              'enum': ['abh_duct', 'plate_holes', 'flange_duct']},
                                 'params': {'type': 'object', 'description': '模板参数字典(键见 template 描述)'},
                                 'out_dir': {'type': 'string', 'default': 'out/cad'},
                                 'name': {'type': 'string', 'description': '文件名前缀'}},
                  'required': ['template']}},
 {'name': 'comsol_k',
  'description': 'COMSOL 数据反推用的波数 k = 2*pi*f / (c0*(1+i*eta))（正分支）。COMSOL 结果拟合请用这一支（共轭分支会给出错误拟合）。',
  'inputSchema': {'type': 'object',
                  'properties': {'f': {'type': 'number', 'description': '频率 Hz'},
                                 'c0': {'type': 'number', 'default': 340.0},
                                 'eta': {'type': 'number', 'default': 0.05}},
                  'required': ['f']}},
 {'name': 'comsol_read_csv',
  'description': '解析 COMSOL Data export CSV（按表头识别：2 个参数列 + 每频点 4 列），返回频点列表、行数、逐频 |p| 统计与 x/y 范围。',
  'inputSchema': {'type': 'object', 'properties': {'path': {'type': 'string'}}, 'required': ['path']}},
 {'name': 'comsol_solve_cmd',
  'description': '生成 2D 无支管 COMSOL 声学求解的待执行命令（只造命令，不执行）。返回 cmd / cwd / success_keyword。',
  'inputSchema': {'type': 'object',
                  'properties': {'name': {'type': 'string'},
                                 'L': {'type': 'number', 'default': 0.75},
                                 'H': {'type': 'number', 'default': 0.15},
                                 'freqs': {'type': 'string', 'description': '逗号分隔', 'default': '150,450,900'},
                                 'mesh': {'type': 'integer', 'default': 1, 'description': 'N 越小越细'},
                                 'c0': {'type': 'number', 'default': 340.0},
                                 'eta': {'type': 'number', 'default': 0.05},
                                 'python': {'type': 'string', 'default': ''},
                                 'cwd': {'type': 'string', 'default': ''}},
                  'required': ['name']}},
 {'name': 'comsol_eval_snippet',
  'description': '生成从 COMSOL 取数的 Java 代码段（EvalGlobal：numerical().create + getReal，结果打到 stdout）。每行最多 20 '
                 '个数。已确认可用路径；numeric()、getEigenvalues、在 mph 里建 Table 都不可用。',
  'inputSchema': {'type': 'object',
                  'properties': {'exprs': {'type': 'array',
                                           'items': {'type': 'string'},
                                           'description': '表达式列表，如 ["abs(ta.S11)"]（物理场 tag 用 ta）'},
                                 'tag': {'type': 'string', 'default': 'ev1'},
                                 'data': {'type': 'string', 'default': 'dset1'}},
                  'required': ['exprs']}},
 {'name': 'comsol_eig',
  'description': '黏热特征值换算：f = |Im|/(2*pi)，衰减 = -|Re| (1/s)，Q = pi*f/|Re|。',
  'inputSchema': {'type': 'object',
                  'properties': {'re': {'type': 'array', 'items': {'type': 'number'}},
                                 'im': {'type': 'array', 'items': {'type': 'number'}}},
                  'required': ['re', 'im']}},
 {'name': 'comsol_health',
  'description': '取数前自检：A 恰为 1.0000（病态解，该档作废）、|S11| 为负（无效）、频点数不足、单元数与 hmax 档位不符、细网格（>17 万）需一频点一进程。被判 SUSPECT '
                 '的数字不要当物理结论引用；报绝对 A 时须同时给出 hmax。',
  'inputSchema': {'type': 'object',
                  'properties': {'freqs_expected': {'type': 'integer'},
                                 'freqs_got': {'type': 'array', 'items': {'type': 'number'}},
                                 's11': {'type': 'array',
                                         'items': {'type': 'number'},
                                         'description': '各频点 |S11|'},
                                 'a': {'type': 'array',
                                       'items': {'type': 'number'},
                                       'description': '各频点 A=1-|S11|^2(或频均 A)'},
                                 'n_elems': {'type': 'integer'},
                                 'hmax': {'type': 'number'},
                                 'solve_ok': {'type': 'boolean', 'default': True},
                                 'one_proc_per_freq': {'type': 'boolean',
                                                       'description': '细网格是否一频点一进程(未知可不传)'}},
                  'required': ['freqs_expected', 'freqs_got']}},
 {'name': 'creo_cmd',
  'description': '构建 Creo 操作命令（只造命令，由你的任务队列执行；成功判据词已内置）。op ∈ '
                 'ensure/smoke/open/export-step/params-set/dims-set/mass。Creo 经 creoson（端口 9056）+ J-Link '
                 '连到打开的 Creo 实例。参数化流程：open → dims-set（改参+regen）→ mass（体积断言）→ export-step。模板须预建尺寸参数；导出主名 ≤31 '
                 '字符（库内已校验）。',
  'inputSchema': {'type': 'object',
                  'properties': {'op': {'type': 'string',
                                        'enum': ['ensure',
                                                 'smoke',
                                                 'open',
                                                 'export-step',
                                                 'params-set',
                                                 'dims-set',
                                                 'mass']},
                                 'file': {'type': 'string', 'description': 'op=open: 纯文件名(x.prt)'},
                                 'dirname': {'type': 'string', 'description': 'op=open/export-step: 目录'},
                                 'stem': {'type': 'string', 'description': 'op=export-step: 导出主名(≤31字符)'},
                                 'kv': {'type': 'string',
                                        'description': "op=params-set/dims-set: 'K=V,K=V' 形式"},
                                 'regen': {'type': 'boolean', 'default': True}},
                  'required': ['op']}},
 {'name': 'creo_status',
  'description': '查询 creoson（9056）/ Creo 是否存活（只读，不拉起、不改状态）。',
  'inputSchema': {'type': 'object', 'properties': {}}},
 {'name': 'abaqus_check',
  'description': 'Abaqus extract 侧脚本（Python 2.7）的静态检查：禁用 flush=，print 中不得有非 ASCII 字符。',
  'inputSchema': {'type': 'object',
                  'properties': {'script': {'type': 'string', 'description': '脚本路径或相对 Abaqus 工作区根的脚本名'},
                                 'ws_root': {'type': 'string', 'default': ''}},
                  'required': ['script']}},
 {'name': 'abaqus_disk',
  'description': '查看 Abaqus 运行根（CAE_ABAQUS_RUN，默认 D:\\temp\\abaqus_batch）所在磁盘的可用空间。',
  'inputSchema': {'type': 'object', 'properties': {'min_free_gb': {'type': 'number', 'default': 20.0}}}},
 {'name': 'abaqus_cmd',
  'description': '构建 Abaqus 四段式命令（gen / run / extract / analyze）：返回 cmd / cwd / '
                 'success_keywords。长时间运行请交给任务队列（如 dsh-quest）执行，不要在本工具里跑。',
  'inputSchema': {'type': 'object',
                  'properties': {'stage': {'type': 'string', 'enum': ['gen', 'run', 'extract', 'analyze']},
                                 'runner': {'type': 'string',
                                            'description': 'gen/run 阶段的脚本名（如 run_my_model.py）'},
                                 'harness': {'type': 'string', 'description': 'analyze 阶段的 harness 名称'},
                                 'tags': {'type': 'string', 'description': '逗号分隔, 不要带引号'},
                                 'slots': {'type': 'integer'},
                                 'cpus': {'type': 'integer'},
                                 'mem_floor_gb': {'type': 'integer'},
                                 'extract_script': {'type': 'string', 'default': 'extract_fields.py'},
                                 'args': {'type': 'array', 'items': {'type': 'string'}}},
                  'required': ['stage']}},
 {'name': 'view3d_drop',
  'description': '把仿真产物投到本机 3D 查看器（拷到它的 inbox，查看器自动转换）：.odb → 动画包（分钟级，Abaqus 后台导出）、.stp/.step → '
                 'stl、.vtk/.vtu 同名_N 序列 → 动画包、.bdf/.nas → stl、.stl/.ply/.glb 直入；path 可传 glob 或目录，alias '
                 '仅单文件时改名。需查看器服务在跑（默认端口 8178，根目录 CAE_VIEW3D_ROOT）。',
  'inputSchema': {'type': 'object',
                  'properties': {'path': {'type': 'string', 'description': '源文件/glob/目录 绝对路径'},
                                 'alias': {'type': 'string', 'description': '入库显示名(含扩展名, 仅单文件)'}},
                  'required': ['path']}},
 {'name': 'view3d_list',
  'description': '查看 3D 查看器状态：在途转换、已入库模型（大小/是否动画包/源文件）、最近失败，并返回访问 URL。pattern 可按模型名过滤。',
  'inputSchema': {'type': 'object',
                  'properties': {'pattern': {'type': 'string', 'default': ''}},
                  'required': []}},
 {'name': 'view3d_clean',
  'description': '删除查看器条目（models 产物 + inbox 源 + 溯源记录一起删）。confirm=false 只列清单不删；true 才执行。name 给模型产物名或源文件 stem。',
  'inputSchema': {'type': 'object',
                  'properties': {'name': {'type': 'string'},
                                 'confirm': {'type': 'boolean', 'default': False}},
                  'required': ['name']}},
 {'name': 'plate_cmd',
  'description': 'Generate a centered-hole plate stress study command (build123d/Gmsh/ccx). Units mm, MPa. No execution.',
  'inputSchema': {'type':'object','required':['out'],'additionalProperties':False,
                  'properties':{'out':{'type':'string','description':'New output folder'},
                                'initial':{'type':'integer','minimum':4},
                                'levels':{'type':'integer','minimum':3,'maximum':7},
                                **{k:{'type':'number'} for k in ('tol','length','width','diameter','thickness','young','poisson','traction')}}}},
 {'name': 'plate_check',
  'description': 'Recompute stress concentration from raw CPS6 tables. With abaqus_dir verify an existing comparison.',
  'inputSchema': {'type':'object','required':['out'],'additionalProperties':False,
                  'properties':{'out':{'type':'string'},'abaqus_dir':{'type':'string'}}}},
 {'name': 'calculix_cmd',
  'description': 'Build a CalculiX cantilever command, no execution. Units mm/N/MPa. study=true refines all axes. charts needs matplotlib.',
  'inputSchema': {'type': 'object', 'additionalProperties': False, 'required': ['out'],
                  'properties': {'out': {'type': 'string', 'description': 'New output directory'},
                                 'study': {'type': 'boolean'}, 'charts': {'type': 'boolean'},
                                 'mesh': {'type': 'array', 'items': {'type':'integer', 'minimum':1},
                                          'minItems':3, 'maxItems':3},
                                 'levels': {'type':'integer', 'minimum':3, 'maximum':6},
                                 'tol': {'type':'number', 'exclusiveMinimum':0, 'exclusiveMaximum':1},
                                 **{k:{'type':'number'} for k in ('length','width','height','young','poisson','load')}}}},
 {'name': 'calculix_check',
  'description': 'Recheck CalculiX study inputs, logs, displacements, reactions and convergence against summary.json.',
  'inputSchema': {'type':'object', 'required':['out'], 'properties':{'out':{'type':'string'}}}},
 {'name':'nastran_model', 'description':MODEL_HELP,
  'inputSchema':{'type':'object','additionalProperties':False,'properties':{
      'description':{'type':'string'},'model':{'type':'object'},'options':{'type':'object'},
      'node':{'type':'integer','minimum':1},'execute':{'type':'boolean','default':False}}}},
 {'name':'nastran_bdf_create',
  'description':'按 nastran_model 的结构化 model 和 options从零生成 BDF。model 示例见 examples/bdf_cases/plate.json，options 默认模态工况。仅创建新文件。',
  'inputSchema':{'type':'object','properties':{'model':{'type':'object'},'output':{'type':'string'},
                 'options':{'type':'object'}},'required':['model','output']}},
 {'name':'nastran_bdf_inspect',
  'description':'读取单文件 BDF 的工况、节点、约束与模型范围。',
  'inputSchema':{'type':'object','properties':{'bdf':{'type':'string'}},'required':['bdf']}},
 {'name':'nastran_bdf_convert',
  'description':'生成一个新的 SOL 103 或 SOL 400 BDF，不覆盖文件、不启动求解。options 含 target、spc_ids、mpc_ids，Modal 还需 method、modes、low、high，Dynamic 还需 duration、dt、lgdisp、loads。详见 examples/bdf_cases。',
  'inputSchema':{'type':'object','properties':{'bdf':{'type':'string'},'output':{'type':'string'},
                 'options':{'type':'object'}},'required':['bdf','output','options']}},
 {'name': 'nastran_cmd',
  'description': '构建 MSC Nastran 求解命令（只造命令，不执行；同 abaqus_cmd / comsol_solve_cmd 模式）。返回 '
                 'cmd（cae_lanes.nastran CLI 包装，末行打 NASTRAN-RUN-OK/FAILED/UNKNOWN）/ raw_cmd（裸 '
                 'nastran.exe）/ cwd / 预期 f06,op2,h5 路径 / 判据。Nastran 在 cwd 写 <job>.f06/.op2/.h5：OP2 '
                 '需 BDF 里 PARAM,POST,-2；HDF5（2020 版）需 MDLPRM,HDF5,2。判据按 f06 文本：USER/SYSTEM '
                 'FATAL MESSAGE 优先（有 FATAL 时末尾仍有 END OF JOB），无 FATAL 且有 END OF JOB 才 ok。',
  'inputSchema': {'type': 'object',
                  'properties': {'bdf': {'type': 'string', 'description': 'BDF 文件绝对路径'},
                                 'workdir': {'type': 'string',
                                             'description': '运行目录（f06/op2/h5 落盘处）；缺省=BDF 所在目录'}},
                  'required': ['bdf']}},
 {'name': 'nastran_check',
  'description': '判定 MSC Nastran f06 文本（rc 不可信）：出现 *** USER/SYSTEM FATAL MESSAGE → '
                 'failed（哪怕末尾有 END OF JOB）；无 FATAL 且有 END OF JOB → ok；否则 unknown。返回 verdict / '
                 'fatal 明细（含模块与下一行说明）/ warnings / 版本。',
  'inputSchema': {'type': 'object',
                  'properties': {'path': {'type': 'string', 'description': 'f06 文件路径（与 text 二选一）'},
                                 'text': {'type': 'string', 'description': 'f06 文本内容（与 path 二选一）'}},
                  'required': []}},
 {'name': 'nastran_op2',
  'description': '读 MSC Nastran OP2（pyNastran）：位移表（最大 |U| 节点与分量；可选 node 查指定节点位移）+ '
                 '应力表峰值（优先 von Mises；CHEXA/CTETRA/CQUAD4 等）。需要可选依赖 pip install '
                 '"cae-lanes[nastran]" 或 CAE_PYNASTRAN_SRC。',
  'inputSchema': {'type': 'object',
                  'properties': {'path': {'type': 'string', 'description': 'OP2 文件路径'},
                                 'node': {'type': 'integer', 'description': '可选：要查询位移的节点号'}},
                  'required': ['path']}},
 {'name': 'nastran_gif',
  'description': 'BDF + HDF5 生成 GIF。内置单阶正弦振型示意、瞬态真实帧、单域线性插值。可指定 mode 和 subcase。',
  'inputSchema': {'type': 'object',
                  'properties': {'bdf': {'type': 'string'}, 'h5': {'type': 'string'},
                                 'mode': {'type': 'integer'}, 'subcase': {'type': 'integer'},
                                 'out': {'type': 'string',
                                         'description': '输出 GIF 绝对路径；缺省 <h5 stem>_deform.gif'},
                                 'frames': {'type': 'integer', 'default': 12},
                                 'rotate': {'type': 'string', 'enum': ['none', 'x90', 'x-90'], 'default': 'none'},
                                 'elev': {'type': 'number', 'default': 20.0},
                                 'azim': {'type': 'number', 'default': -60.0},
                                 'duration': {'type': 'integer', 'default': 600},
                                 'highlight': {'type': 'string', 'default': ''},
                                 'region': {'type': 'string', 'default': ''}},
                  'required': ['bdf', 'h5']}},
 {'name': 'mesh_refine',
  'description': 'PanaParaMesher（parallel_tetmesh，LGPL）并行四面体网格细化：粗网格 .inp → METIS 分区 + MPI '
                 'h-refinement（每级单元 ×8）→ 分区 .inp（界面节点已同步，无需合并）。粗网格可用 HyperMesh / Gmsh / Patran '
                 '等导出。mode=plan（默认）：校验+估规模+写 ctrl.json 并返回待执行命令；mode=run：小网格（输出 ≤200 '
                 '万单元）在线直跑并转换校验；mode=convert：把二进制结果（*_rst_.refined_json）转 part<i>.inp。工作区须为 ASCII（默认 '
                 'CAE_PANA_WORK/<stem>/，中文路径源文件会自动拷入）。numSubdivision 每加 1 单元 ×8；64GB 单机建议输出 ≤1.5 亿单元。',
  'inputSchema': {'type': 'object',
                  'properties': {'inp_file': {'type': 'string', 'description': '粗网格 .inp 绝对路径(C3D4 四面体)'},
                                 'mode': {'type': 'string',
                                          'enum': ['plan', 'run', 'convert'],
                                          'default': 'plan'},
                                 'out_dir': {'type': 'string',
                                             'description': '工作区（须 ASCII）；缺省 <CAE_PANA_WORK>/<stem>/'},
                                 'num_subdivision': {'type': 'integer',
                                                     'default': 1,
                                                     'description': '细化级数, 单元×8^n'},
                                 'num_partition': {'type': 'integer',
                                                   'description': '分区数(≥numCore, 多分区降内存峰值)'},
                                 'num_core': {'type': 'integer', 'description': 'MPI 进程数; 缺省 min(8, cpu/2)'},
                                 'num_smooth': {'type': 'integer', 'default': 0, 'description': '光顺迭代次数'},
                                 'par_metis': {'type': 'integer',
                                               'default': 0,
                                               'description': '1=ParMETIS 并行分区(大规模)'},
                                 'output_int_type': {'type': 'integer',
                                                     'default': 0,
                                                     'description': '0=全局唯一节点ID(可视化友好); 1=分区局部ID(超大规模)'},
                                 'export_inp': {'type': 'integer', 'default': 1}},
                  'required': ['inp_file']}},
 {'name': 'mesh_check',
  'description': '.inp 网格计数：统计 *NODE/*ELEMENT 行，支持单文件 / 目录 / glob（如 part*.inp）。可选 expect_elements '
                 '对总量核对（±5%）；名义总量 = 粗网格单元数 × 8^numSubdivision。',
  'inputSchema': {'type': 'object',
                  'properties': {'paths': {'type': 'array',
                                           'items': {'type': 'string'},
                                           'description': '.inp 路径或 glob 列表'},
                                 'expect_elements': {'type': 'integer'}},
                  'required': ['paths']}},
 {'name': 'judge_log',
  'description': '按日志文本判定成功/失败（exit code 不可信）：命中关键词 = ok；出现 Abaqus Error / Traceback / getWMI = failed；否则 '
                 'unknown。',
  'inputSchema': {'type': 'object',
                  'properties': {'text': {'type': 'string'},
                                 'keywords': {'type': 'array', 'items': {'type': 'string'}}},
                  'required': ['text', 'keywords']}},
 {'name': 'tikz_flow',
  'description': '科研流程图（TikZ 学术印刷风）：描述节点和边即可，样式与布局库负责（低饱和配色/衬线/圆角/回环虚线；竖排主链，回环/越级边自动侧绕）。产出 .tex + .pdf（+ '
                 '.png）。',
  'inputSchema': {'type': 'object',
                  'properties': {'nodes': {'type': 'array',
                                           'description': '按主链顺序; 每项 {id:ASCII标识符, '
                                                          'kind:data|model|proc|gate|done, title, desc?}',
                                           'items': {'type': 'object'}},
                                 'edges': {'type': 'array',
                                           'description': '每项 {from, to, label?, style?:flow|back|skip}; '
                                                          '相邻=直箭头, to在前=回环虚线, 越级=侧绕',
                                           'items': {'type': 'object'}},
                                 'out_dir': {'type': 'string', 'description': '产物目录(绝对路径)'},
                                 'name': {'type': 'string', 'default': 'flow', 'description': '产物文件名 stem'}},
                  'required': ['nodes', 'edges', 'out_dir']}},
 {'name': 'render_mermaid',
  'description': '把 mermaid 源码渲染成 PNG（本地 mermaid.min.js + 系统 Edge）。标签里的竖线要转义成 &#124;；配色用源码内 '
                 'classDef。width/height 只是画布上限，截图按内容裁剪。',
  'inputSchema': {'type': 'object',
                  'properties': {'code': {'type': 'string',
                                          'description': 'mermaid 源码(flowchart/sequence/... 任意图型)'},
                                 'out_png': {'type': 'string', 'description': '输出 PNG 绝对路径'},
                                 'width': {'type': 'integer', 'default': 1600},
                                 'height': {'type': 'integer', 'default': 1000}},
                  'required': ['code', 'out_png']}},
 {'name': 'cae_cases',
  'description': '内置案例空间（Case Space）：列出可复现案例，并标注本机哪些依赖已就位（COMSOL / Abaqus / Creo / Nastran / PanaParaMesher / view3d / build123d）。传 id 看单个案例。',
  'inputSchema': {'type': 'object',
                  'properties': {'id': {'type': 'string', 'description': '可选：案例 id（如 offline-demo / mesh-refine / cad-param）'}}}}]



def _t(name, **kw):
    return {'name': name, **kw}


def handle_tool_call(name, args):
    if name == 'comsol_k':
        from comsol import k_comsol
        k = k_comsol(float(args['f']), float(args.get('c0', 340.0)), float(args.get('eta', 0.05)))
        return 'k = %.8f%+.8fj\n|k|=%.8f  Im(k)=%+.8f (Im<0, 衰减系数 alpha=-Im(k))' % (
            k.real, k.imag, abs(k), k.imag)
    if name == 'comsol_read_csv':
        from comsol import read_comsol_csv
        res = read_comsol_csv(args['path'])
        lines = ['freqs=%s rows=%d' % ([('%g' % f) for f in res.freqs], res.rows)]
        for f in res.freqs:
            data = res.field(f)
            ps = [abs(p) for _, _, p in data]
            xs = [x for x, _, _ in data]
            lines.append('f=%-8g |p| min/mean/max = %.6f/%.6f/%.6f  x∈[%.3f,%.3f]'
                         % (f, min(ps), sum(ps) / len(ps), max(ps), min(xs), max(xs)))
        return '\n'.join(lines)
    if name == 'comsol_solve_cmd':
        nm = str(args['name'])
        py = args.get('python') or _cfg.ABAQUS_PY3
        cwd = args.get('cwd') or WS_FALLBACK
        freqs = str(args.get('freqs', '150,450,900'))
        # 直接形态: 用 -m 调 CLI, 路径参数化(quest 预检只认 ASCII 相对路径)
        cli_arg = ('--name %s --L %.4f --H %.4f --freqs %s --mesh %d --c0 %.1f --eta %.4f'
                   % (nm, float(args.get('L', 0.75)), float(args.get('H', 0.15)),
                      freqs, int(args.get('mesh', 1)), float(args.get('c0', 340.0)),
                      float(args.get('eta', 0.05))))
        real_cmd = ('"%s" -m cae_lanes.comsol %s' % (py, cli_arg))
        return json.dumps({
            'cmd': real_cmd, 'cwd': cwd,
            'success_keyword': 'SIMLIB_%s_DONE' % nm.upper(),
            'note': '用你安装的 Python 运行; 长任务交给任务队列(如 dsh-quest)派发',
        }, ensure_ascii=False, indent=2)
    if name == 'comsol_eval_snippet':
        from comsol import java_eval_global
        return java_eval_global(list(args['exprs']),
                                tag=str(args.get('tag', 'ev1')),
                                data=str(args.get('data', 'dset1')))
    if name == 'comsol_eig':
        from comsol import eig_freq_q
        lams = [complex(r, i) for r, i in zip(args['re'], args['im'])]
        rows = eig_freq_q(lams)
        return '\n'.join('#%d  f=%12.2f Hz  decay=%10.4f 1/s  Q=%10.2f' % (n, *row)
                         for n, row in enumerate(rows))
    if name == 'comsol_health':
        from comsol import health_check
        verdict, issues = health_check(
            freqs_expected=int(args['freqs_expected']),
            freqs_got=args.get('freqs_got') or [],
            S11_abs=args.get('s11'), A=args.get('a'),
            n_elems=args.get('n_elems'), hmax=args.get('hmax'),
            solve_ok=bool(args.get('solve_ok', True)),
            one_proc_per_freq=args.get('one_proc_per_freq'))
        return ('%s%s' % (verdict, '' if not issues else '\n' + '\n'.join('- ' + i for i in issues)))
    if name == 'creo_cmd':
        op = str(args['op'])
        py = _cfg.ABAQUS_PY3
        base = '"%s" -m cae_lanes.creo' % py
        keywords = {'ensure': 'CREO-ENSURE-DONE', 'smoke': 'CREO-SMOKE-DONE',
                    'open': 'CREO-OPEN-DONE', 'export-step': 'CREO-EXPORT-DONE',
                    'params-set': 'CREO-SET-DONE', 'dims-set': 'CREO-SET-DONE',
                    'mass': 'CREO-MASS-DONE'}[op]
        extra = ''
        if op == 'open':
            extra = ' open --f %s --d %s' % (args['file'], args['dirname'])
        elif op == 'export-step':
            extra = ' export-step --n %s --d %s' % (args['stem'], args['dirname'])
        elif op in ('params-set', 'dims-set'):
            extra = ' %s --set "%s"%s' % ('params' if op == 'params-set' else 'dims',
                                          args['kv'], ' --regen' if args.get('regen', True) else '')
        elif op == 'mass':
            extra = ' mass'
        return json.dumps({
            'cmd': base + extra, 'cwd': WS_FALLBACK,
            'success_keyword': keywords,
            'note': '用你安装的 Python 运行; 长任务交给任务队列(如 dsh-quest)派发',
        }, ensure_ascii=False, indent=2)
    if name == 'creo_status':
        import socket as _s
        out = []
        sk = _s.socket(); sk.settimeout(1.5)
        try:
            sk.connect(('127.0.0.1', 9056)); out.append('creoson(9056): UP')
        except Exception:
            out.append('creoson(9056): DOWN（用 creo_cmd op=ensure 拉起）')
        finally:
            sk.close()
        return '\n'.join(out)
    if name == 'abaqus_check':
        from abaqus import AbaqusBatch
        ab = AbaqusBatch(ws_root=args.get('ws_root') or WS_FALLBACK)
        issues = ab.py27_static_check(args['script'])
        return ('PASS: 0 问题' if not issues
                else 'FAIL(%d):\n' % len(issues) + '\n'.join(issues[:20]))
    if name == 'abaqus_disk':
        from abaqus import AbaqusBatch
        ab = AbaqusBatch()
        ok, gb = ab.disk_ok(float(args.get('min_free_gb', 20.0)))
        return '可用 %.1f GB (门槛 %.1f): %s' % (gb, float(args.get('min_free_gb', 20.0)),
                                                 'OK' if ok else '不足, 先清理(odb 150-330MB/卡)')
    if name == 'abaqus_cmd':
        from abaqus import AbaqusBatch, RunSpec
        ab = AbaqusBatch()
        stage = args['stage']
        tags = args.get('tags') or None
        if stage == 'gen':
            spec = ab.build_gen(args.get('runner') or 'gen_palm_geom.py', args.get('args'))
        elif stage == 'run':
            spec = ab.build_run(args.get('runner') or 'run_palm_geom.py', tags=tags,
                                slots=args.get('slots'), cpus=args.get('cpus'),
                                mem_floor_gb=args.get('mem_floor_gb'))
        elif stage == 'extract':
            spec = ab.build_extract(tags=tags,
                                    script=args.get('extract_script', 'extract_fields.py'))
        else:
            spec = ab.build_analyze(args['harness'], args.get('args'))
        d = dict(spec)
        d['quest_hint'] = spec.quest_hint
        return json.dumps(d, ensure_ascii=False, indent=2)
    if name == 'view3d_drop':
        from view3d import drop
        return json.dumps(drop(args['path'], args.get('alias')),
                          ensure_ascii=False, indent=2)
    if name == 'view3d_list':
        from view3d import status
        return json.dumps(status(args.get('pattern') or None),
                          ensure_ascii=False, indent=2)
    if name == 'view3d_clean':
        from view3d import clean
        return json.dumps(clean(args['name'], bool(args.get('confirm', False))),
                          ensure_ascii=False, indent=2)
    if name == 'cad_build':
        try:
            from .cad_build import build as _cad_build
        except ImportError:
            from cad_build import build as _cad_build
        template = args.get('template', '')
        params = args.get('params') or {}
        out_dir = args.get('out_dir') or 'out/cad'
        nm = args.get('name') or template
        result = _cad_build(template, params, out_dir=out_dir, name=nm)
        return {'tool': name, 'result': result}

    if name == 'mesh_refine':
        from panamesh import plan_refine, run_refine, convert_results
        mode = str(args.get('mode', 'plan'))
        if mode == 'convert':
            parts = convert_results(args['out_dir'])
            return json.dumps({'ok': True, 'output_dir': args['out_dir'],
                               'partitions': len(parts),
                               'total_elements': sum(p['elements'] for p in parts),
                               'total_nodes': sum(p['nodes'] for p in parts),
                               'per_partition': parts},
                              ensure_ascii=False, indent=2)
        fn = run_refine if mode == 'run' else plan_refine
        r = fn(args['inp_file'], args.get('out_dir'),
               num_subdivision=int(args.get('num_subdivision', 1)),
               num_partition=args.get('num_partition'),
               num_core=args.get('num_core'),
               num_smooth=int(args.get('num_smooth', 0)),
               par_metis=int(args.get('par_metis', 0)),
               output_int_type=int(args.get('output_int_type', 0)),
               export_inp=int(args.get('export_inp', 1)))
        return json.dumps(r, ensure_ascii=False, indent=2)
    if name == 'mesh_check':
        from panamesh import check
        return json.dumps(check(args['paths'], args.get('expect_elements')),
                          ensure_ascii=False, indent=2)
    if name == 'judge_log':
        from abaqus import AbaqusBatch
        v, found = AbaqusBatch.judge_log(args['text'], args['keywords'])
        return 'verdict=%s keywords_found=%s' % (v, found or [])
    if name == 'tikz_flow':
        from flow_tikz import build_flow
        r = build_flow(args['nodes'], args['edges'], args['out_dir'],
                       args.get('name', 'flow'))
        return 'FLOW-OK ' + json.dumps(r, ensure_ascii=False)
    if name == 'render_mermaid':
        from mermaid_render import render_png
        p = render_png(args['code'], args['out_png'],
                       int(args.get('width', 1600)), int(args.get('height', 1000)))
        return 'MERMAID-PNG-OK %s' % p
    if name in ('plate_cmd', 'plate_check'):
        if __package__:
            from . import plate
        else:
            import plate
        if name == 'plate_cmd':
            return json.dumps(plate.build_run(**args), ensure_ascii=False)
        from pathlib import Path as PlatePath
        ref = PlatePath(args['abaqus_dir']) if args.get('abaqus_dir') else None
        return json.dumps(plate.summarize(PlatePath(args['out']), ref, verify=True), ensure_ascii=False)
    if name in ('calculix_cmd', 'calculix_check'):
        if __package__:
            from . import calculix
        else:
            import calculix
        result = calculix.build_run(**args) if name == 'calculix_cmd' else calculix.check(args['out'])
        return json.dumps(result, ensure_ascii=False, indent=2)
    if name in ('nastran_model', 'nastran_bdf_inspect', 'nastran_bdf_convert', 'nastran_bdf_create'):
        if not __package__ and os.path.dirname(_HERE) not in sys.path:
            sys.path.insert(0, os.path.dirname(_HERE))
        from cae_lanes.nastran_cases import preprocess
        if name == 'nastran_model':
            from cae_lanes.nastran_workflow import workflow
            if set(args) - {'description','model','options','node','execute'}:
                raise ValueError('Unexpected workflow argument')
            result = workflow(**args)
        elif name == 'nastran_bdf_create':
            from cae_lanes.nastran_create import create
            result = create(args['model'], args['output'], args.get('options'))
        elif name == 'nastran_bdf_convert':
            if not isinstance(args['options'], dict):
                raise ValueError('options must be an object')
            result = preprocess(args['bdf'], args['options'], args['output'])
        else:
            result = preprocess(args['bdf'])
        return json.dumps(result, ensure_ascii=False)
    if name in ('nastran_cmd', 'nastran_check', 'nastran_op2', 'nastran_gif'):
        try:
            from . import nastran as _nas
        except ImportError:
            import nastran as _nas
        if name == 'nastran_cmd':
            return json.dumps(_nas.build_run(args['bdf'], workdir=args.get('workdir')),
                              ensure_ascii=False, indent=2)
        if name == 'nastran_check':
            if args.get('path'):
                res = _nas.judge_f06_file(args['path'])
            elif args.get('text') is not None:
                res = _nas.judge_f06(args['text'])
            else:
                raise ValueError('nastran_check 需要 path 或 text')
            return _nas.f06_summary_text(res)
        if name == 'nastran_op2':
            res = _nas.read_op2(args['path'], node=args.get('node'))
            return _nas.op2_summary_text(res)
        out = args.get('out') or os.path.splitext(args['h5'])[0] + '_deform.gif'
        res = _nas.run_gif(args['bdf'], args['h5'], out, mode=args.get('mode'), subcase=args.get('subcase'),
                           frames=int(args.get('frames', 12)),
                           rotate=args.get('rotate', 'none'),
                           elev=float(args.get('elev', 20.0)),
                           azim=float(args.get('azim', -60.0)),
                           duration=int(args.get('duration', 600)),
                           highlight=args.get('highlight', '') or '',
                           region=args.get('region', '') or '')
        return json.dumps(res, ensure_ascii=False, indent=2)
    if name == 'cae_cases':
        try:
            from .cases import cases_text
        except ImportError:
            from cases import cases_text
        return cases_text(args.get('id'))
    raise ValueError('unknown tool: %s' % name)


def rpc_result(rid, result):
    sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': rid, 'result': result},
                                ensure_ascii=False) + '\n')
    sys.stdout.flush()


def rpc_error(rid, code, message):
    sys.stdout.write(json.dumps({'jsonrpc': '2.0', 'id': rid,
                                 'error': {'code': code, 'message': message}},
                                ensure_ascii=False) + '\n')
    sys.stdout.flush()


def main():
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
        except Exception:
            continue
        method = req.get('method', '')
        rid = req.get('id')
        if method == 'initialize':
            rpc_result(rid, {'protocolVersion': PROTOCOL,
                             'capabilities': {'tools': {}},
                             'serverInfo': SERVER_INFO})
        elif method == 'notifications/initialized':
            pass
        elif method == 'ping':
            rpc_result(rid, {})
        elif method == 'tools/list':
            rpc_result(rid, {'tools': TOOLS})
        elif method == 'tools/call':
            try:
                out = handle_tool_call(req['params']['name'], req['params'].get('arguments') or {})
                rpc_result(rid, {'content': [{'type': 'text', 'text': str(out)}]})
            except Exception as e:
                rpc_result(rid, {'content': [{'type': 'text', 'text': 'ERROR: %s' % e}],
                                 'isError': True})
        elif rid is not None:
            rpc_error(rid, -32601, 'method not found: %s' % method)
        # 其余通知类: 忽略


if __name__ == '__main__':
    main()
