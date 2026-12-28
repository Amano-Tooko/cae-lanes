# -*- coding: utf-8 -*-
"""cae-lanes 机器指纹配置：全部可用环境变量覆盖（CAE_* 前缀）。

本文件默认值对应"参考装机"（Windows + 三家软件默认盘符布局）。换机器时：
  ① 改这里，或 ② 设环境变量（优先），如 CAE_COMSOL_ROOT=D:/COMSOL/Multiphysics。
路径一律正斜杠或双反斜杠；不要以反斜杠结尾。
"""
import os


def ccx_command(*, strict=False):
    import shutil
    import subprocess
    exe = os.environ.get('CAE_CCX_EXE', 'ccx')
    found = shutil.which(exe)
    if found:
        return [os.path.abspath(found)]
    if strict and os.path.isfile(exe):
        raise PermissionError('ccx exists but is not executable. Check permissions and CAE_CCX_EXE.')
    if os.name == 'nt' and exe == 'ccx' and shutil.which('wsl.exe'):
        cmd = ['wsl.exe', '-d', os.environ.get('CAE_CCX_DISTRO', 'Ubuntu'), '--exec']
        try:
            probe = subprocess.run(cmd + ['which', 'ccx'], capture_output=True, timeout=10, check=False)
            if probe.returncode == 0:
                return cmd + ['ccx']
            if strict:
                response = (probe.stdout + probe.stderr).replace(b'\x00', b'')
                detail = 'Wsl/E_ACCESSDENIED' if b'E_ACCESSDENIED' in response else 'ccx unavailable'
                raise RuntimeError(f'{detail} in WSL ({cmd[2]}). Run Python inside Ubuntu or set CAE_CCX_EXE to native ccx.')
        except (OSError, subprocess.TimeoutExpired):
            if strict:
                raise
    return []


def _p(key, default):
    v = os.environ.get(key)
    return v if v else default

# ── COMSOL ─────────────────────────────────────────────
COMSOL_ROOT = _p('CAE_COMSOL_ROOT', r'D:\COMSOL64\Multiphysics')
COMSOL_BATCH = os.path.join(COMSOL_ROOT, 'bin', 'win64', 'comsolbatch.exe')
COMSOL_JAVAC = os.path.join(COMSOL_ROOT, 'java', 'win64', 'jre', 'bin', 'javac.exe')
COMSOL_PLUGINS = os.path.join(COMSOL_ROOT, 'plugins', '*')
COMSOL_WORKDIR = _p('CAE_COMSOL_WORKDIR', r'D:\comsol_work')

# ── Abaqus ─────────────────────────────────────────────
ABAQUS_WS_ROOT = _p('CAE_ABAQUS_WS', '')        # 你的 abaqus_batch 工作区根（造卡/runner 所在）
ABAQUS_RUN_ROOT = _p('CAE_ABAQUS_RUN', r'D:\temp\abaqus_batch')  # 求解运行根（odb 落盘处, 大盘!）
ABAQUS_PY3 = _p('CAE_PY3', r'D:\python\python.exe')              # 分析侧 Python3
ABAQUS_TORCH_PY3 = _p('CAE_TORCH_PY3', '')                       # 含 torch 的 Python3（可空）

# ── Creo（creoson 链路） ────────────────────────────────
CREO_ROOT = _p('CAE_CREO_ROOT', r'D:\PTC\Creo 12.4.0.0')
CREO_EXE = _p('CAE_CREO_EXE', os.path.join(CREO_ROOT, 'Parametric', 'bin', 'parametric.exe'))
CREO_COMMON = os.path.join(CREO_ROOT, 'Common Files')
CREO_OTK_JAR = os.path.join(CREO_COMMON, 'text', 'java', 'otk.jar')
CREOSON_DIR = _p('CAE_CREOSON_DIR', os.path.join(os.path.expanduser('~'), 'dsh-plugins', 'creoson'))
CREOSON_PORT = int(_p('CAE_CREOSON_PORT', '9056'))

# ── view3d（手机 3D 查看器投递链路） ─────────────────────
VIEW3D_ROOT = _p('CAE_VIEW3D_ROOT', r'D:\view3d')   # view3d-server.py 根目录
VIEW3D_PORT = int(_p('CAE_VIEW3D_PORT', '8178'))

# ── MSC Nastran（本机 2020 SP1 实测） + nastran-gif-tool ──
def _nastran_root():
    import glob
    if os.name == 'nt':
        drives = [os.environ.get('SystemDrive', 'C:'), 'D:', 'E:']
        roots = [os.path.join(d + os.sep, 'MSC.Software', 'MSC_Nastran') for d in drives]
        roots.append(os.path.join(os.environ.get('ProgramFiles', r'C:\Program Files'), 'MSC.Software', 'MSC_Nastran'))
        for root in roots:
            for folder in sorted(glob.glob(os.path.join(root, '*')), reverse=True):
                if os.path.isfile(os.path.join(folder, 'bin', 'nastran.exe')):
                    return folder
    return os.path.join(os.path.expanduser('~'), 'MSC_Nastran')


def _nastran_paths():
    import shutil
    root = os.getenv('CAE_NASTRAN_ROOT')
    exe = os.getenv('CAE_NASTRAN_EXE')
    filename = 'nastran.exe' if os.name == 'nt' else 'nastran'
    if not root and not exe:
        exe = shutil.which(filename)
    if exe:
        exe = os.path.abspath(exe)
        return root or os.path.dirname(os.path.dirname(exe)), exe
    root = root or _nastran_root()
    return root, os.path.join(root, 'bin', filename)


NASTRAN_ROOT, NASTRAN_EXE = _nastran_paths()
NASTRAN_GIF_TOOL = _p('CAE_NASTRAN_GIF_TOOL', r'D:\nastran-gif-tool')  # master 分支: gif_tool_v2.py
PYNASTRAN_SRC = _p('CAE_PYNASTRAN_SRC', r'D:\pyNastran-main\pyNastran-main')  # 未 pip 安装时的源码兜底

# ── PanaParaMesher（并行四面体网格细化, parallel_tetmesh） ─
# 安装记录见 D:\parallel_tetmesh\parallel_tetmesh\BUILD_NOTES.md
PANA_ROOT = _p('CAE_PANA_ROOT', r'D:\parallel_tetmesh\parallel_tetmesh')
PANA_BIN = os.path.join(PANA_ROOT, 'sdk', 'win64', '2017', 'Release')
PANA_EXE = os.path.join(PANA_BIN, 'PanaPara.exe')
PANA_READ_EXE = os.path.join(PANA_BIN, 'ResultRead.exe')
PANA_MPIEXEC = _p('CAE_PANA_MPIEXEC', 'mpiexec')   # 须在 PATH(MS-MPI)
# 工作根必须 ASCII：PanaPara 内部窄字符路径, 中文路径会 mojibake
PANA_WORK_ROOT = _p('CAE_PANA_WORK', r'D:\panamesh')


# ── 环境变量总表（README 同步；改配置优先设环境变量） ──────────────
ENV_VARS = [
    ('CAE_COMSOL_ROOT', 'COMSOL 安装目录（<root>/bin/win64/comsolbatch.exe 与 java/.../javac.exe 由它派生）', COMSOL_ROOT),
    ('CAE_COMSOL_WORKDIR', 'COMSOL 工作目录', COMSOL_WORKDIR),
    ('CAE_ABAQUS_WS', 'Abaqus 工作区根（runner/作业脚本所在目录）', ABAQUS_WS_ROOT),
    ('CAE_ABAQUS_RUN', 'Abaqus 求解运行根（.odb 落盘处，需大磁盘）', ABAQUS_RUN_ROOT),
    ('CAE_PY3', '分析侧 Python 3 解释器', ABAQUS_PY3),
    ('CAE_TORCH_PY3', '带 torch 的 Python 3（可空）', ABAQUS_TORCH_PY3),
    ('CAE_CREO_ROOT', 'Creo 安装根（Parametric/bin/parametric.exe 与 Common Files 由它派生）', CREO_ROOT),
    ('CAE_CREO_EXE', 'Creo 可执行文件（缺省由 CAE_CREO_ROOT 派生）', CREO_EXE),
    ('CAE_CREOSON_DIR', 'creoson 目录', CREOSON_DIR),
    ('CAE_CREOSON_PORT', 'creoson 端口（默认 9056）', CREOSON_PORT),
    ('CAE_VIEW3D_ROOT', 'view3d 根目录', VIEW3D_ROOT),
    ('CAE_VIEW3D_PORT', 'view3d 端口（默认 8178）', VIEW3D_PORT),
    ('CAE_NASTRAN_ROOT', 'MSC Nastran 安装根（<root>/bin/nastran.exe 由它派生）', NASTRAN_ROOT),
    ('CAE_NASTRAN_EXE', 'nastran.exe（缺省由 CAE_NASTRAN_ROOT 派生）', NASTRAN_EXE),
    ('CAE_NASTRAN_GIF_TOOL', 'nastran-gif-tool 目录（master 分支，含 gif_tool_v2.py）', NASTRAN_GIF_TOOL),
    ('CAE_PYNASTRAN_SRC', 'pyNastran 源码目录（未 pip 安装时作 sys.path 兜底）', PYNASTRAN_SRC),
    ('CAE_PANA_ROOT', 'PanaParaMesher（parallel_tetmesh）根目录', PANA_ROOT),
    ('CAE_PANA_MPIEXEC', 'MPI 启动器（默认 mpiexec，需在 PATH）', PANA_MPIEXEC),
    ('CAE_PANA_WORK', 'PanaPara 工作根（必须 ASCII）', PANA_WORK_ROOT),
]


def _version():
    try:
        from importlib.metadata import version
        return version('cae-lanes')
    except Exception:
        return 'dev'


def doctor_main():
    """本机环境体检：哪些路径就位、缺哪些可选依赖、该设哪个环境变量。"""
    import importlib.util
    import shutil
    import sys as _sys
    try:
        _sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass
    print('cae-lanes doctor — Python %s, cae-lanes %s' % (_sys.version.split()[0], _version()))
    print('')
    print('Path config (override with env vars; current value shown):')
    ccx = ccx_command()
    print('  [OK] CalculiX      ' + ' '.join(ccx) if ccx else '  [--] CalculiX      set CAE_CCX_EXE or install ccx')
    checks = [
        ('COMSOL', COMSOL_BATCH, 'CAE_COMSOL_ROOT'),
        ('Abaqus', ABAQUS_RUN_ROOT, 'CAE_ABAQUS_RUN'),
        ('Creo', CREO_EXE, 'CAE_CREO_ROOT'),
        ('Nastran', NASTRAN_EXE, 'CAE_NASTRAN_ROOT'),
        ('nastran-gif-tool', os.path.join(NASTRAN_GIF_TOOL, 'gif_tool_v2.py'), 'CAE_NASTRAN_GIF_TOOL'),
        ('PanaParaMesher', PANA_EXE, 'CAE_PANA_ROOT'),
        ('view3d', VIEW3D_ROOT, 'CAE_VIEW3D_ROOT'),
    ]
    for label, path, var in checks:
        ok = os.path.exists(path)
        print('  [%s] %-14s %s' % ('OK' if ok else '--', label, path))
        if not ok:
            print('       -> set %s (or edit cae_lanes/config.py)' % var)
    print('')
    print('Optional Python dependencies:')
    opts = [
        ('matplotlib', 'CalculiX charts', 'pip install "cae-lanes[calculix]"'),
        ('build123d', 'cad_build / builder lane', 'pip install "cae-lanes[cad]"'),
        ('creopyson', 'creo lane', 'pip install "cae-lanes[creo]"'),
        ('pyNastran', 'nastran lane: read OP2 (op2 displacements/stresses)', 'pip install "cae-lanes[nastran]"'),
        ('pymupdf (fitz)', 'tikz_flow PNG export', 'pip install "cae-lanes[diagrams]"'),
        ('playwright', 'render_mermaid', 'pip install "cae-lanes[diagrams]"'),
    ]
    for mod, what, hint in opts:
        name = 'fitz' if mod.startswith('pymupdf') else mod
        ok = importlib.util.find_spec(name) is not None
        if not ok and name == 'pyNastran' and os.path.isdir(PYNASTRAN_SRC):
            ok = True
            what = what + ' (source fallback via CAE_PYNASTRAN_SRC)'
        print('  [%s] %-16s %s' % ('OK' if ok else '--', mod, what))
        if not ok:
            print('       -> %s' % hint)
    print('')
    print('External commands:')
    for exe, what in [('mpiexec', 'PanaParaMesher parallel run'), ('pdflatex', 'tikz_flow'),
                      ('xelatex', 'tikz_flow (CJK)')]:
        ok = shutil.which(exe) is not None
        print('  [%s] %s (%s)' % ('OK' if ok else '--', exe, what))
    print('')
    print('Env vars (table):')
    for var, desc, cur in ENV_VARS:
        print('  %-18s %s' % (var, desc))
    print('')
    print('DOCTOR_DONE')


if __name__ == '__main__':
    doctor_main()
