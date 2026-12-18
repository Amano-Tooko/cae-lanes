# -*- coding: utf-8 -*-
"""cae_lanes.nastran —— MSC Nastran 批处理链的编排层封装（MSC Nastran 2020 SP1 实测）。

角色定位（同 abaqus lane）：**造命令 + 判日志 + 读结果 + 出图**，重活交任务队列。
  [x] build_run(): 生成求解命令（MCP 只造命令不执行；CLI `run` 才真跑）
  [x] judge_f06(): 按 f06 文本判定：FATAL 优先；无 FATAL 且有 END OF JOB 才 ok
      （rc 不可信；END OF JOB 也不可信——USER FATAL 之后 f06 末尾照样有 END OF JOB）
  [x] read_op2(): pyNastran 读 OP2 位移 / 应力（最大位移节点、最大 von Mises）
  [x] run_gif(): 调 nastran-gif-tool（gif_tool_v2.py）出变形 GIF
  [x] 可选：nastran → view3d（view3d_drop 收 .bdf；现有 autodrop 只认 CTRIA3/CQUAD4 壳单元，
      CHEXA 实体梁不支持——实体模型请用 GIF 或自行转 STL）

实测要点（MSC Nastran 2020 SP1，D:\\MSC.Software\\MSC_Nastran\\2020sp1）：
  - `nastran.exe job.bdf` 在 cwd 写 job.f06/.op2/.log；`batch=yes` 在 2020 Windows
    上会报 USER WARNING "not available on this platform"（无害但没必要传）。
  - OP2：`PARAM,POST,-2` 输出当前格式 OP2（OMACHPR=NO）。
  - HDF5：2020 版只写 `PARAM,POST,-2` **不会**生成 .h5；bulk 里要写 `MDLPRM,HDF5,2`
    （2022.2+ 推荐 HDF5OUT；旧写法 MDLPRM,HDF5,1/2/3 在 2020 仍可用）。
  - SOL 101 静态 HDF5 只有域 ID=1；nastran-gif-tool 只取 DOMAIN_ID>=2 → frames: 0 →
    `ValueError: need at least one array to concatenate`。所以 `run_gif()` 对单域静态结果
    自动合成 N 帧 ramp（复制 .h5 → 位移 × k/(N-1)，域 ID=2..N+1，t=帧号；原文件不动），
    多域（瞬态等）直接用原 h5。
  - SOL 103 模态 HDF5 存的是 EIGENVECTOR 不是 DISPLACEMENT（且 MAT1 必须带 RHO，否则
    USER FATAL 4683 MASS MATRIX NEEDED）；gif_tool 目前不认，本模块明确报错不瞎画。
  - pyNastran 读 OP2 时把 INFO/WARNING 打到 stdout；MCP stdio 的 stdout 是 JSON-RPC 通道，
    read_op2() 内部已重定向（否则协议流被污染）。
"""
import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import time

try:
    from . import config as _cfg  # package mode
except ImportError:
    import config as _cfg        # standalone MCP mode

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(HERE)

DISP_KEY = 'NASTRAN/RESULT/NODAL/DISPLACEMENT'
DOMAINS_KEY = 'NASTRAN/RESULT/DOMAINS'
EIGENVECTOR_KEY = 'NASTRAN/RESULT/NODAL/EIGENVECTOR'

_FATAL_RE = re.compile(r'\*\*\*\s*(USER|SYSTEM)\s+FATAL\s+MESSAGE(?:\s+(\d+))?(?:\s*\(([^)]*)\))?', re.I)


class NastranError(RuntimeError):
    pass


# ── f06 文本判定 ────────────────────────────────────────────────────────
def judge_f06(text):
    """按 f06 文本判定，返回 dict：verdict='ok'|'failed'|'unknown' + 细节。

    规则（实测）：
      - 出现 `*** USER FATAL MESSAGE nnn (MOD)` / `*** SYSTEM FATAL MESSAGE ...` → failed；
        紧邻下一非空行作为 detail（例：4683 → MASS MATRIX NEEDED FOR EIGENVALUE ANALYSIS）。
      - 无 FATAL 且出现 `END OF JOB` → ok。
      - 其余 → unknown（f06 可能没写完/没生成）。
    注意：失败的 f06 末尾同样有 `* * * END OF JOB * * *`，所以 FATAL 必须先判。
    """
    if not isinstance(text, str):
        text = str(text)
    lines = text.splitlines()
    fatals = []
    for i, line in enumerate(lines):
        m = _FATAL_RE.search(line)
        if m:
            detail = ''
            for j in range(i + 1, min(i + 4, len(lines))):
                s = lines[j].strip()
                if s and s.upper() != 'FATAL ERROR':
                    detail = s[:200]
                    break
            fatals.append({'line': i + 1, 'kind': m.group(1).lower(),
                           'code': m.group(2) or '', 'module': m.group(3) or '',
                           'text': line.strip()[:200], 'detail': detail})
            continue
        if not fatals and re.search(r'(?:^|\s)FATAL ERROR\s*$', line):
            fatals.append({'line': i + 1, 'kind': 'fatal', 'code': '', 'module': '',
                           'text': line.strip()[:200], 'detail': ''})
    end_of_job = any('END OF JOB' in l for l in lines)
    warnings = sum(1 for l in lines if 'USER WARNING MESSAGE' in l)
    version = None
    for l in lines[:120]:
        m = re.search(r'Version\s+([0-9A-Za-z._\-]+)', l)
        if m:
            version = m.group(1)
            break
    if fatals:
        verdict = 'failed'
    elif end_of_job:
        verdict = 'ok'
    else:
        verdict = 'unknown'
    return {'verdict': verdict, 'fatal_count': len(fatals), 'fatals': fatals,
            'end_of_job': end_of_job, 'warnings': warnings,
            'version': version, 'chars': len(text), 'lines': len(lines)}


def judge_f06_file(path):
    with open(path, encoding='utf-8', errors='replace') as fh:
        res = judge_f06(fh.read())
    res['path'] = os.path.abspath(path)
    return res


def f06_summary_text(res):
    lines = ['verdict=%s  version=%s  end_of_job=%s  fatal=%d  warnings=%d'
             % (res.get('verdict'), res.get('version') or '?', res.get('end_of_job'),
                res.get('fatal_count', 0), res.get('warnings', 0))]
    for f in res.get('fatals', []):
        lines.append('  FATAL line %s: %s%s%s'
                     % (f.get('line'), f.get('text', '')[:110],
                        (' — ' + f['detail']) if f.get('detail') else '',
                        (' [module %s]' % f['module']) if f.get('module') else ''))
    return '\n'.join(lines)


# ── OP2 读数（pyNastran） ────────────────────────────────────────────────
def _import_op2_class():
    """静默导入 pyNastran（它导入时会跑 git describe，缺 .git 就往 stderr 喷 fatal；
    fd 2 临时重定向到 devnull，避免污染任务队列的日志尾/判定词所在末行）。"""
    buf = io.StringIO()
    saved_fd = None
    devnull = None
    try:
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            try:
                if os.name == 'nt':
                    devnull = open(os.devnull, 'w')
                    saved_fd = os.dup(2)
                    os.dup2(devnull.fileno(), 2)
                try:
                    from pyNastran.op2.op2 import OP2
                    return OP2
                except Exception:
                    src = getattr(_cfg, 'PYNASTRAN_SRC', '')
                    if src and os.path.isdir(src) and src not in sys.path:
                        sys.path.insert(0, src)
                        from pyNastran.op2.op2 import OP2
                        return OP2
                    raise
            finally:
                if saved_fd is not None:
                    os.dup2(saved_fd, 2)
                    os.close(saved_fd)
                    saved_fd = None
                if devnull is not None:
                    devnull.close()
                    devnull = None
    except Exception:
        raise NastranError(
            'pyNastran 不可用：pip install "cae-lanes[nastran]"；或把 CAE_PYNASTRAN_SRC '
            '指向 pyNastran 源码目录（PyPI 1.4.x 锁 numpy<2，Python 3.13 需用源码版）')


def _grid_ids(arr):
    """pyNastran 新版的节点号在 node_gridtype[:, 0]；旧版是 node_ids。"""
    g = getattr(arr, 'node_gridtype', None)
    if g is not None:
        try:
            return g[:, 0].astype(int)
        except Exception:
            pass
    nd = getattr(arr, 'node_ids', None)
    if nd is not None:
        return nd.astype(int)
    return None


def _iter_stress_arrays(op2):
    """扫出 OP2 上的应力数组（pyNastran 新版属性名含点，如 'stress.chexa_stress'）。"""
    seen = set()
    for name in dir(op2):
        if 'stress' not in name.lower() or name.startswith('_'):
            continue
        if name in ('is_stress', 'is_stress_flag'):
            continue
        try:
            v = getattr(op2, name)
        except Exception:
            continue
        if not isinstance(v, dict):
            continue
        for key, arr in v.items():
            if id(arr) in seen or not hasattr(arr, 'data'):
                continue
            seen.add(id(arr))
            yield name, key, arr


def read_op2(path, node=None):
    """读 OP2：位移 + 应力摘要（pyNastran）。node=可选节点号（如梁端节点），附带该点位移。"""
    if not os.path.isfile(path):
        raise NastranError('找不到 OP2 文件: %s' % path)
    try:
        import numpy as np
    except Exception:
        raise NastranError('读 OP2 需要 numpy（pip install numpy）')
    OP2 = _import_op2_class()
    buf = io.StringIO()
    try:
        # pyNastran 把 INFO/WARNING 打到 stdout；MCP stdio 协议流不能被污染
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(io.StringIO()):
            op2 = OP2(debug=False)
            op2.read_op2(path)
    except Exception as exc:
        raise NastranError('pyNastran 读 OP2 失败: %s（%s）' % (path, exc))
    out = {'file': os.path.abspath(path), 'displacements': [], 'stresses': [],
           'reader': 'pyNastran', 'reader_log_chars': len(buf.getvalue())}

    # ---- 位移 ----
    disp_dict = getattr(op2, 'displacements', None) or {}
    for subcase, arr in disp_dict.items():
        data = arr.data
        d0 = data[0] if data.ndim == 3 else data
        if d0.ndim != 2 or d0.shape[1] < 6:
            continue
        ids = _grid_ids(arr)
        trans = d0[:, :3]
        mag = np.sqrt((trans ** 2).sum(axis=1))
        imax = int(mag.argmax())
        row = {
            'subcase': int(subcase) if str(subcase).lstrip('-').isdigit() else str(subcase),
            'table': getattr(arr, 'table_name', '') or '',
            'ntimes': int(getattr(arr, 'ntimes', 1) or 1),
            'n_nodes': int(d0.shape[0]),
            'max_translation': float(mag[imax]),
            'max_translation_node': int(ids[imax]) if ids is not None else None,
            'max_translation_xyz': [float(x) for x in trans[imax]],
            'max_abs_by_component': {
                'TX': float(np.abs(d0[:, 0]).max()), 'TY': float(np.abs(d0[:, 1]).max()),
                'TZ': float(np.abs(d0[:, 2]).max()), 'RX': float(np.abs(d0[:, 3]).max()),
                'RY': float(np.abs(d0[:, 4]).max()), 'RZ': float(np.abs(d0[:, 5]).max())},
        }
        if node is not None and ids is not None:
            hits = np.where(ids == int(node))[0]
            if hits.size:
                k = int(hits[0])
                row['node'] = {'id': int(node), 'xyz': [float(x) for x in d0[k]],
                               'translation': float(mag[k])}
        out['displacements'].append(row)

    # ---- 应力 ----
    for name, key, arr in _iter_stress_arrays(op2):
        try:
            data = arr.data
            d0 = data[0] if data.ndim == 3 else data
            if d0.ndim != 2 or d0.shape[1] < 6:
                continue
            try:
                headers = [str(h).lower() for h in arr.headers]
            except Exception:
                headers = []
            vm_idx = None
            for cand in ('von_mises', 'vonmises', 'von_mises_stress'):
                if cand in headers:
                    vm_idx = headers.index(cand)
                    break
            d0f = d0.astype(float)
            if vm_idx is not None:
                vm = d0f[:, vm_idx]
                vm_src = 'column:' + headers[vm_idx]
            elif all(c in headers for c in ('oxx', 'oyy', 'ozz', 'txy', 'tyz', 'txz')):
                ixx, iyy, izz = headers.index('oxx'), headers.index('oyy'), headers.index('ozz')
                ixy, iyz, ixz = headers.index('txy'), headers.index('tyz'), headers.index('txz')
                sxx, syy, szz = d0f[:, ixx], d0f[:, iyy], d0f[:, izz]
                txy, tyz, txz = d0f[:, ixy], d0f[:, iyz], d0f[:, ixz]
                vm = np.sqrt(0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2)
                             + 3.0 * (txy ** 2 + tyz ** 2 + txz ** 2))
                vm_src = 'computed:oxx/oyy/ozz/txy/tyz/txz'
            else:
                vm = np.abs(d0f[:, :6]).max(axis=1)
                vm_src = 'fallback:max|component 0..5| (not von Mises)'
            irow = int(vm.argmax())
            eid = None
            nid = None
            en = getattr(arr, 'element_node', None)
            if en is not None:
                try:
                    eid = int(en[irow, 0])
                    nid = int(en[irow, 1])
                except Exception:
                    pass
            out['stresses'].append({
                'name': name, 'subcase': int(key) if str(key).lstrip('-').isdigit() else str(key),
                'element': getattr(arr, 'element_name', '') or '',
                'table': getattr(arr, 'table_name', '') or '',
                'n_rows': int(d0f.shape[0]), 'n_components': int(d0f.shape[1]),
                'headers': headers,
                'peak': float(vm[irow]), 'peak_kind': vm_src,
                'peak_eid': eid, 'peak_node': nid,
                'max_abs_component': float(np.abs(d0f[:, :6]).max()),
            })
        except Exception as exc:  # 单个应力表解析失败不拖垮整体
            out['stresses'].append({'name': name, 'error': str(exc)[:200]})
    return out


def op2_summary_text(res):
    lines = ['OP2: %s  (reader=%s)' % (res.get('file'), res.get('reader'))]
    if not res['displacements']:
        lines.append('  displacements: (none)')
    for d in res['displacements']:
        lines.append('  DISP subcase=%s table=%s ntimes=%d n_nodes=%d' % (
            d['subcase'], d['table'], d['ntimes'], d['n_nodes']))
        lines.append('    max |U| = %.6g  at node %s  (Ux,Uy,Uz)=(%.6g, %.6g, %.6g)' % (
            d['max_translation'], d['max_translation_node'], *d['max_translation_xyz']))
        c = d['max_abs_by_component']
        lines.append('    max |TX|/|TY|/|TZ| = %.6g / %.6g / %.6g' % (c['TX'], c['TY'], c['TZ']))
        if 'node' in d:
            n = d['node']
            lines.append('    node %d: (Ux,Uy,Uz)=(%.6g, %.6g, %.6g) |U|=%.6g' % (
                n['id'], n['xyz'][0], n['xyz'][1], n['xyz'][2], n['translation']))
    if not res['stresses']:
        lines.append('  stresses: (none)')
    for s in res['stresses']:
        if 'error' in s:
            lines.append('  STRESS %s: parse error: %s' % (s.get('name'), s['error']))
            continue
        lines.append('  STRESS %s [%s] subcase=%s rows=%d cols=%d' % (
            s['name'], s['element'], s['subcase'], s['n_rows'], s['n_components']))
        lines.append('    peak %.6g (%s) at eid=%s node=%s ; max|component|=%.6g' % (
            s['peak'], s['peak_kind'], s['peak_eid'], s['peak_node'], s['max_abs_component']))
    return '\n'.join(lines)


# ── HDF5 结果（帧检查 / 静态单域 → GIF ramp 合成） ─────────────────────────
def read_h5_info(path):
    """看 HDF5（NH5RDB）里的域与结果数据集：DOMAINS、DISPLACEMENT / EIGENVECTOR 的域列表。"""
    import h5py
    import numpy as np
    if not os.path.isfile(path):
        raise NastranError('找不到 HDF5 文件: %s' % path)
    with h5py.File(path, 'r') as f:
        if DOMAINS_KEY not in f:
            raise NastranError('HDF5 里没有 %s（不是 MSC Nastran NH5RDB 结果？）' % DOMAINS_KEY)
        doms = f[DOMAINS_KEY][:]
        rows = []
        for r in doms:
            names = doms.dtype.names or ()
            rows.append({
                'id': int(r['ID']) if 'ID' in names else None,
                'subcase': int(r['SUBCASE']) if 'SUBCASE' in names else None,
                'step': int(r['STEP']) if 'STEP' in names else None,
                'analysis': int(r['ANALYSIS']) if 'ANALYSIS' in names else None,
                'time_freq_eigr': float(r['TIME_FREQ_EIGR']) if 'TIME_FREQ_EIGR' in names else None,
                'mode': int(r['MODE']) if 'MODE' in names else None,
            })
        info = {'file': os.path.abspath(path), 'domains': rows, 'results': {}}
        for key in (DISP_KEY, EIGENVECTOR_KEY):
            if key not in f:
                continue
            a = f[key][:]
            names = a.dtype.names or ()
            if 'DOMAIN_ID' not in names:
                continue
            d = {'rows': int(a.shape[0]),
                 'domain_ids': sorted(int(x) for x in np.unique(a['DOMAIN_ID']))}
            if all(c in names for c in ('X', 'Y', 'Z')):
                mag = np.sqrt(a['X'].astype(float) ** 2 + a['Y'].astype(float) ** 2
                              + a['Z'].astype(float) ** 2)
                d['max_translation'] = float(mag.max())
                if 'ID' in names:
                    d['max_translation_node'] = int(a['ID'][int(mag.argmax())])
            info['results'][os.path.basename(key).lower()] = d
        info['datasets'] = []
        f.visititems(lambda n, o: info['datasets'].append(n) if isinstance(o, h5py.Dataset) else None)
    return info


def prepare_gif_h5(h5_path, frames=12, out_path=None):
    """给 nastran-gif-tool 准备可用的 HDF5；返回 (h5_used, info)。

    - 原生多帧：DISPLACEMENT 里有 DOMAIN_ID>=2（非线性的多个时间步等）→ 原样用；
    - 静态单域：DISPLACEMENT 只有 DOMAIN_ID=1（SOL 101）→ 复制一份 .anim.h5，
      合成 frames 帧 ramp：域 ID=2..frames+1，位移 = 静态位移 × k/(frames-1)，
      TIME_FREQ_EIGR = k（仅帧序号，非物理时间），原 h5 不动；
    - 没有 DISPLACEMENT（例如 SOL 103 模态只有 EIGENVECTOR）→ 明确报错，不瞎画。
    """
    import h5py
    import numpy as np
    if not os.path.isfile(h5_path):
        raise NastranError('找不到 HDF5 文件: %s' % h5_path)
    h5_abs = os.path.abspath(h5_path)
    with h5py.File(h5_abs, 'r') as f:
        has_disp = DISP_KEY in f
        if has_disp:
            disp = f[DISP_KEY][:]
            dom_ids = sorted(int(x) for x in np.unique(disp['DOMAIN_ID']))
        else:
            dom_ids = []
    real = [d for d in dom_ids if d >= 2]
    if real:
        return h5_abs, {'used': h5_abs, 'source': h5_abs, 'frames': len(real),
                        'synthesized': False, 'source_domain_ids': dom_ids,
                        'note': 'native multi-domain displacement in HDF5'}
    if 1 not in dom_ids:
        ev = ''
        with h5py.File(h5_abs, 'r') as f:
            if EIGENVECTOR_KEY in f:
                ev = '（发现 EIGENVECTOR 模态结果；nastran-gif-tool 只读 DISPLACEMENT，不直接支持模态）'
        raise NastranError('HDF5 里没有可动画的位移：需要 %s 且 DOMAIN_ID>=2；实际域=%s%s'
                           % (DISP_KEY, dom_ids, ev))
    frames = max(2, int(frames))
    out = os.path.abspath(out_path) if out_path else os.path.splitext(h5_abs)[0] + '.anim.h5'
    if out == h5_abs:
        raise NastranError('合成帧输出不能覆盖原 HDF5: %s' % out)
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    shutil.copy2(h5_abs, out)
    with h5py.File(out, 'r+') as f:
        doms = f[DOMAINS_KEY][:]
        disp = f[DISP_KEY][:]
        names_d = doms.dtype.names or ()
        base = doms[doms['ID'] == 1]
        if base.size == 0:
            raise NastranError('DOMAINS 里没有 ID=1 的静态域，无法合成帧')
        dom_list = [doms]
        disp_list = [disp]
        for k in range(frames):
            frac = float(k) / float(frames - 1)
            nd = base.copy()
            nd['ID'] = 2 + k
            if 'SUBCASE' in names_d:
                nd['SUBCASE'] = 1
            if 'STEP' in names_d:
                nd['STEP'] = k
            if 'TIME_FREQ_EIGR' in names_d:
                nd['TIME_FREQ_EIGR'] = float(k)   # 仅帧序号（gif 标题 t=k s）
            dom_list.append(nd)
            dd = disp.copy()
            dd['DOMAIN_ID'] = 2 + k
            for comp in ('X', 'Y', 'Z', 'RX', 'RY', 'RZ'):
                if comp in (dd.dtype.names or ()):
                    dd[comp] = dd[comp] * frac
            disp_list.append(dd)
        new_doms = np.concatenate(dom_list)
        new_disp = np.concatenate(disp_list)
        del f[DOMAINS_KEY]
        f.create_dataset(DOMAINS_KEY, data=new_doms)
        del f[DISP_KEY]
        f.create_dataset(DISP_KEY, data=new_disp)
    return out, {'used': out, 'source': h5_abs, 'frames': frames, 'synthesized': True,
                 'source_domain_ids': dom_ids,
                 'note': 'SOL101 静态 HDF5 仅域 ID=1；gif_tool 只取 DOMAIN_ID>=2 → 复制后合成 %d 帧 '
                         'ramp（位移×k/%d，t=帧号 k，非物理时间）；原 h5 未改' % (frames, frames - 1)}


def _gif_script(gif_tool=None):
    tool = gif_tool or getattr(_cfg, 'NASTRAN_GIF_TOOL', '')
    if tool and str(tool).lower().endswith('.py'):
        return str(tool)
    return os.path.join(str(tool), 'gif_tool_v2.py')


def run_gif(bdf, h5_path, out, gif_tool=None, python=None, frames=12, rotate='none',
            elev=20.0, azim=-60.0, duration=600, highlight='', region='', timeout=300):
    """调 nastran-gif-tool（gif_tool_v2.py）出变形 GIF；返回 dict（ok/gif/bytes/frames/…）。

    gif_tool 需要（其子进程 Python）：numpy、h5py、matplotlib、Pillow。缺依赖会抛 NastranError 并带尾部日志。
    """
    if not os.path.isfile(bdf):
        raise NastranError('找不到 BDF: %s' % bdf)
    script = _gif_script(gif_tool)
    if not os.path.isfile(script):
        raise NastranError(
            '找不到 nastran-gif-tool: %s（git clone -b master '
            'https://github.com/Amano-Tooko/nastran-gif-tool <dir>，再设 CAE_NASTRAN_GIF_TOOL）' % script)
    py = python or getattr(_cfg, 'ABAQUS_PY3', '') or sys.executable
    if not os.path.isfile(py):
        py = sys.executable
    out = os.path.abspath(out)
    os.makedirs(os.path.dirname(out) or '.', exist_ok=True)
    used_h5, prep = prepare_gif_h5(h5_path, frames=frames)
    cmd = [py, script, '--bdf', os.path.abspath(bdf), '--h5', used_h5, '--out', out,
           '--rotate', rotate or 'none', '--elev', str(elev), '--azim', str(azim),
           '--duration', str(int(duration))]
    if highlight:
        cmd += ['--highlight', str(highlight)]
    if region:
        cmd += ['--region', str(region)]
    t0 = time.time()
    try:
        pr = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise NastranError('nastran-gif-tool 超时（%ss）: %s' % (timeout, out))
    secs = time.time() - t0
    console = ((pr.stdout or '') + '\n' + (pr.stderr or '')).strip()
    m = re.search(r'nodes:\s*(\d+)\s+edges:\s*(\d+)\s+frames:\s*(\d+)', console)
    nodes = int(m.group(1)) if m else None
    edges = int(m.group(2)) if m else None
    nframes = int(m.group(3)) if m else None
    if pr.returncode != 0 or not os.path.isfile(out) or os.path.getsize(out) == 0:
        tail = '\n'.join(console.splitlines()[-15:])
        raise NastranError('nastran-gif-tool 失败（rc=%s，%d 帧）: %s\n%s'
                           % (pr.returncode, nframes or 0, out, tail[-1200:]))
    return {'ok': True, 'gif': out, 'bytes': os.path.getsize(out), 'seconds': round(secs, 2),
            'nodes': nodes, 'edges': edges, 'frames': nframes, 'prep': prep,
            'gif_tool': script, 'python': py}


# ── 运行命令构建 / 执行（执行只在任务队列/CLI 里做，MCP 不跑求解） ────────────
def build_run(bdf, workdir=None, nastran_exe=None, python=None):
    """构建 Nastran 求解命令规格（dict）：cmd(CLI 包装) / raw_cmd(裸 nastran) / cwd / 判据。"""
    bdf_abs = os.path.abspath(bdf)
    if not os.path.isfile(bdf_abs):
        raise NastranError('找不到 BDF 文件: %s' % bdf_abs)
    exe = nastran_exe or getattr(_cfg, 'NASTRAN_EXE', '')
    if not exe or not os.path.isfile(exe):
        raise NastranError('找不到 nastran.exe: %s（设 CAE_NASTRAN_ROOT 或 CAE_NASTRAN_EXE）' % exe)
    wd = os.path.abspath(workdir or os.path.dirname(bdf_abs))
    os.makedirs(wd, exist_ok=True)
    py = python or getattr(_cfg, 'ABAQUS_PY3', '') or sys.executable
    stem = os.path.splitext(os.path.basename(bdf_abs))[0]
    cli_cmd = '"%s" -m cae_lanes.nastran run --bdf "%s" --workdir "%s"' % (py, bdf_abs, wd)
    raw_cmd = '"%s" "%s"' % (exe, bdf_abs)
    return {
        'cmd': cli_cmd, 'raw_cmd': raw_cmd, 'cwd': wd, 'bdf': bdf_abs, 'exe': exe,
        'f06': os.path.join(wd, stem + '.f06'), 'op2': os.path.join(wd, stem + '.op2'),
        'h5': os.path.join(wd, stem + '.h5'), 'log': os.path.join(wd, stem + '.log'),
        'success_keyword': 'NASTRAN-RUN-OK',
        'failure_keywords': ['NASTRAN-RUN-FAILED', 'NASTRAN-RUN-UNKNOWN'],
        'notes': ('MCP 不在这里跑求解。Nastran 在 cwd 写 <job>.f06/.op2/.h5（HDF5 需 BDF bulk 里 '
                  'MDLPRM,HDF5,2；OP2 需 PARAM,POST,-2）。判据按 f06 文本：有 USER/SYSTEM FATAL MESSAGE '
                  '即 failed（哪怕末尾有 END OF JOB）；无 FATAL 且有 END OF JOB 才 ok。'
                  'cmd 走 cae_lanes.nastran CLI（末行打 NASTRAN-RUN-OK/FAILED/UNKNOWN）；'
                  'raw_cmd 是裸 nastran.exe，需自行用 nastran_check 判 f06。'),
    }


def execute(bdf, workdir=None, timeout=1800, extra_args=None, python=None):
    """真跑 Nastran（仅任务队列 / CLI 进程内调用），按 f06 文本判定，不看退出码。"""
    spec = build_run(bdf, workdir=workdir, python=python)
    exe, bdf_abs, wd = spec['exe'], spec['bdf'], spec['cwd']
    f06 = spec['f06']
    old_mtime = os.path.getmtime(f06) if os.path.exists(f06) else None
    cmd = [exe, bdf_abs] + list(extra_args or [])
    t0 = time.time()
    try:
        pr = subprocess.run(cmd, cwd=wd, capture_output=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {'verdict': 'unknown', 'timeout': True, 'seconds': time.time() - t0,
                'cmd': cmd, 'cwd': wd, 'f06': None, 'artifacts': {},
                'note': 'nastran 超时 %ss' % timeout}
    secs = time.time() - t0
    enc = 'mbcs' if os.name == 'nt' else 'utf-8'
    console = ((pr.stdout or b'').decode(enc, errors='replace') + '\n'
               + (pr.stderr or b'').decode(enc, errors='replace'))
    verdict = None
    f06_res = None
    if not os.path.isfile(f06):
        verdict = {'verdict': 'unknown', 'fatal_count': 0, 'fatals': [], 'end_of_job': False,
                   'warnings': 0, 'version': None, 'note': 'f06 未生成'}
    else:
        new_mtime = os.path.getmtime(f06)
        if old_mtime is not None and new_mtime <= old_mtime + 1e-6:
            verdict = {'verdict': 'unknown', 'fatal_count': 0, 'fatals': [], 'end_of_job': False,
                       'warnings': 0, 'version': None,
                       'note': 'f06 未更新（疑似旧结果，stale）——不采用'}
        else:
            f06_res = judge_f06_file(f06)
            verdict = f06_res
    log_exit = None
    if os.path.isfile(spec['log']):
        try:
            with open(spec['log'], encoding='utf-8', errors='replace') as fh:
                lt = fh.read()
            m = re.search(r'NSEXIT:\s*EXIT\((-?\d+)\)', lt)
            if m:
                log_exit = int(m.group(1))
        except Exception:
            pass
    artifacts = {}
    for k in ('f06', 'op2', 'h5', 'log'):
        p = spec[k]
        if os.path.isfile(p):
            artifacts[k] = {'path': p, 'bytes': os.path.getsize(p)}
    return {'verdict': verdict.get('verdict'), 'f06': f06_res or verdict,
            'seconds': round(secs, 2), 'rc': pr.returncode, 'log_exit': log_exit,
            'cmd': cmd, 'cwd': wd, 'artifacts': artifacts,
            'console_tail': '\n'.join(console.splitlines()[-12:])}


# ── CLI ────────────────────────────────────────────────────────────────
def main(argv=None):
    import argparse
    if argv is None:
        argv = sys.argv[1:]
    ap = argparse.ArgumentParser(
        prog='cae-lanes-nastran',
        description='cae-lanes MSC Nastran lane: run / check f06 / read op2 / h5 info / deform GIF')
    sub = ap.add_subparsers(dest='cmd')

    p_run = sub.add_parser('run', help='run nastran.exe on a BDF and judge the f06 text')
    p_run.add_argument('--bdf', required=True)
    p_run.add_argument('--workdir', default=None)
    p_run.add_argument('--timeout', type=int, default=1800)

    p_chk = sub.add_parser('check', help='judge an f06 file (FATAL first, then END OF JOB)')
    p_chk.add_argument('--f06', required=True)

    p_op2 = sub.add_parser('op2', help='read OP2 displacements/stresses (pyNastran)')
    p_op2.add_argument('--op2', required=True)
    p_op2.add_argument('--node', type=int, default=None)

    p_h5 = sub.add_parser('h5', help='inspect HDF5 domains / result datasets')
    p_h5.add_argument('--h5', required=True)

    p_gif = sub.add_parser('gif', help='deformed-shape GIF via nastran-gif-tool')
    p_gif.add_argument('--bdf', required=True)
    p_gif.add_argument('--h5', required=True)
    p_gif.add_argument('--out', required=True)
    p_gif.add_argument('--frames', type=int, default=12, help='static ramp frames (only if single-domain)')
    p_gif.add_argument('--rotate', default='none', choices=['none', 'x90', 'x-90'])
    p_gif.add_argument('--elev', type=float, default=20.0)
    p_gif.add_argument('--azim', type=float, default=-60.0)
    p_gif.add_argument('--duration', type=int, default=600)
    p_gif.add_argument('--highlight', default='')
    p_gif.add_argument('--region', default='')

    args = ap.parse_args(argv)
    if not args.cmd:
        ap.print_help()
        return 0

    if args.cmd == 'run':
        res = execute(args.bdf, workdir=args.workdir, timeout=args.timeout)
        print('VERDICT: %s  (%.2fs, rc=%s, log_exit=%s)' % (
            res['verdict'], res['seconds'], res.get('rc'), res.get('log_exit')))
        print('cwd: %s' % res['cwd'])
        print(f06_summary_text(res['f06']))
        for k, a in res['artifacts'].items():
            print('  artifact %-3s %9d bytes  %s' % (k, a['bytes'], a['path']))
        op2p = os.path.join(res['cwd'], os.path.splitext(os.path.basename(args.bdf))[0] + '.op2')
        if res['verdict'] == 'ok' and os.path.isfile(op2p):
            try:
                print(op2_summary_text(read_op2(op2p)))
            except Exception as exc:
                print('op2 summary skipped: %s' % exc)
        tail = (res.get('console_tail') or '').strip()
        if tail:
            print('--- console tail ---')
            print('\n'.join(tail.splitlines()[-8:]))
        print('NASTRAN-RUN-%s' % {'ok': 'OK', 'failed': 'FAILED', 'unknown': 'UNKNOWN'}.get(res['verdict'], 'UNKNOWN'))
        return 0

    if args.cmd == 'check':
        res = judge_f06_file(args.f06)
        print(f06_summary_text(res))
        print('NASTRAN-CHECK-%s' % {'ok': 'OK', 'failed': 'FAILED', 'unknown': 'UNKNOWN'}.get(res['verdict'], 'UNKNOWN'))
        return 0

    if args.cmd == 'op2':
        print(op2_summary_text(read_op2(args.op2, node=args.node)))
        return 0

    if args.cmd == 'h5':
        info = read_h5_info(args.h5)
        print('HDF5: %s  datasets=%d' % (info['file'], len(info['datasets'])))
        for r in info['domains']:
            print('  domain id=%-3s subcase=%-3s step=%-3s analysis=%-3s mode=%-3s time_freq_eigr=%s'
                  % (r['id'], r['subcase'], r['step'], r['analysis'], r['mode'], r['time_freq_eigr']))
        for k, v in info['results'].items():
            print('  %s: rows=%d domain_ids=%s max_translation=%s node=%s'
                  % (k, v['rows'], v['domain_ids'], v.get('max_translation'), v.get('max_translation_node')))
        print('NASTRAN-H5-OK')
        return 0

    if args.cmd == 'gif':
        try:
            res = run_gif(args.bdf, args.h5, args.out, frames=args.frames, rotate=args.rotate,
                          elev=args.elev, azim=args.azim, duration=args.duration,
                          highlight=args.highlight, region=args.region)
        except Exception as exc:
            print('NASTRAN-GIF-FAILED: %s' % exc)
            return 0
        print('gif: %s  bytes=%d  frames=%s  nodes=%s  edges=%s  seconds=%.2f'
              % (res['gif'], res['bytes'], res['frames'], res['nodes'], res['edges'], res['seconds']))
        print('prep: synthesized=%s frames=%s source=%s' % (
            res['prep']['synthesized'], res['prep']['frames'], res['prep']['source']))
        if res['prep'].get('note'):
            print('note: %s' % res['prep']['note'])
        print('NASTRAN-GIF-OK %s' % res['gif'])
        return 0
    return 0


if __name__ == '__main__':
    sys.exit(main())
