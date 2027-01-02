"""Pick a trusted launcher on the PC. The phone never selects an executable or a directory."""
from pathlib import Path
import os
import subprocess
import sys
from tkinter import Tk, filedialog, messagebox

def enroll(ui,base,launcher):
    """Create a new trusted registration in an empty folder. No Standard job."""
    from tkinter import ttk
    from hashlib import sha256
    selected=filedialog.askopenfilename(title='已核查的独立工作副本 / Trusted copy',filetypes=[('CAE','.cae')])
    if not selected:return 0
    where=filedialog.askdirectory(title='空的模型库 / Empty model folder',mustexist=True)
    if not where:return 0
    src,library=Path(selected),Path(where)
    if (any(not p.is_absolute() or str(p).startswith('//') or str(p).startswith(chr(92)*2)
            or p.is_symlink() or getattr(p,'is_junction',lambda:False)() for p in (src,library))
        or not src.is_file() or src.suffix.lower()!='.cae' or not 0<src.stat().st_size<=80000000
        or not str(library).isascii() or not library.is_dir() or any(library.iterdir())
        or library.resolve().is_relative_to(base.resolve())):
        messagebox.showerror('CAE Pocket','需要本机可信 CAE 副本和软件目录外的空英文目录。\nUse a trusted CAE copy and a separate empty ASCII folder.')
        return 1
    stamp=sha256(src.read_bytes()).hexdigest()
    ui.title('CAE Pocket   /   Workstation')
    pane=ttk.Frame(ui,padding=24)
    pane.pack()
    ttk.Label(pane,text='登记装配副本   /   Enroll assembly',font=('TkDefaultFont',15)).pack(anchor='w')
    ttk.Label(pane,text='Abaqus/CAE 2022    ·    .cae    ·    mm / N / s / t').pack(anchor='w',pady=9)
    ttk.Label(pane,text='输入指纹   SHA256\n'+stamp[:32]+'\n'+stamp[32:]).pack(anchor='w')
    ttk.Label(pane,text='只提取模型与网格。求解仍需单独批准。\nExport only. Solving needs separate approval.').pack(anchor='w',pady=12)
    status=ttk.Label(pane,text='请确认来源可信 / Trusted copies only')
    status.pack(anchor='w')
    result=[0]
    def begin():
        go.state(['disabled'])
        if any(library.iterdir()) or sha256(src.read_bytes()).hexdigest()!=stamp:
            status.config(text='输入已变更 / Input changed')
            result[0]=1
            return
        status.config(text='正在导出… / Exporting…')
        script=base/'tools/canvas_abc/edge_review14.py'
        proc=subprocess.Popen([sys.executable,'-B',script,library/'native09','--enroll','--cae',launcher,
                               '--source',src],cwd=base,env=dict(os.environ,PYTHONPATH=str(base)),
                              creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        ui.protocol('WM_DELETE_WINDOW',lambda:None)
        def done():
            if proc.poll() is None:
                ui.after(300,done)
                return
            ok=proc.returncode==0 and (library/'native09/editor/source.json').is_file() and sha256((library/'native09/trusted.cae').read_bytes()).hexdigest()==stamp
            result[0]=0 if ok else 1
            status.config(text='已登记 · 用 abaqus.cmd 连接 / Ready' if ok else '导出失败 · 请检查日志 / Check export log')
            ui.protocol('WM_DELETE_WINDOW',ui.destroy)
            go.config(text='关闭 / Close',command=ui.destroy)
            go.state(['!disabled'])
        done()
    go=ttk.Button(pane,text='确认登记   /   Enroll copy',command=begin)
    go.pack(fill='x',pady=8)
    ui.deiconify()
    ui.mainloop()
    return result[0]


def main():
    base=Path(__file__).resolve().parent
    ui=Tk()
    ui.withdraw()
    if not str(base).isascii() or not (base/'preflight.py').is_file():
        messagebox.showerror('CAE Pocket','请解压到纯英文路径，如 D:\\CAE-Pocket。\nExtract the station ZIP to a short ASCII path.')
        return 1
    command=filedialog.askopenfilename(title='Abaqus 2022 · 请选择本机可信启动器 / Select trusted abq2022.bat',
                                       filetypes=[('Abaqus 2022','abq2022.bat')])
    if not command:return 0
    path=Path(command)
    if path.name.lower()!='abq2022.bat' or not path.is_file() or path.is_symlink() or not path.is_absolute() or str(path).startswith('\\\\'):
        messagebox.showerror('CAE Pocket','请选择本机 abq2022.bat / Local abq2022.bat required')
        return 1
    if sys.argv[1:]==['--enroll']:return enroll(ui,base,path)
    library=base/'examples/pocket-workstation'
    own=messagebox.askyesnocancel('CAE Pocket','选自己的模型目录？选“否”使用公开样例。\nSelect a model folder? No uses the public examples.')
    if own is None:return 0
    if own:
        selected=filedialog.askdirectory(title='专用模型目录 / Dedicated model folder',mustexist=True)
        if not selected:return 0
        library=Path(selected)
    if (not library.is_absolute() or str(library).startswith('\\\\') or library.is_symlink()
            or getattr(library,'is_junction',lambda:False)() or not library.is_dir()
            or library==library.parent or library==Path.home() or library==base
            or library.resolve().is_relative_to((base/'jobs').resolve())):
        messagebox.showerror('CAE Pocket','请选择独立的本地模型目录 / Select a dedicated local model folder')
        return 1
    files=sorted(f.name for f in library.iterdir() if f.suffix.lower() in ('.step','.stp','.inp','.orbit'))
    extra=[]
    registered=library/'native09'
    bare=(library/'bare18/manifest.json').is_file()
    pure=own and (library/'geometry27').is_dir()
    if own and (library/'geometry28').is_dir():
        if not messagebox.askyesno('CAE Pocket','允许配对设备编辑纯几何装配？电脑 geometry28.cmd 核对划分。\nAllow assembly editing and PC-reviewed meshing?'):
            return 0
        pure=True
        extra=['--native-copy']
        files.append('Assembly geometry')
    elif pure:
        if not messagebox.askyesno('CAE Pocket','允许已配对设备浏览纯几何并请求划分？请在 geometry.cmd 核对。\nEnable pure geometry and PC-reviewed meshing?'):
            return 0
        extra=['--native-copy']
        files.append('Pure geometry')
    elif own and ((registered/'editor/source.json').is_file() or bare):
        if registered.is_symlink() or registered.resolve().parent!=library.resolve():
            messagebox.showerror('CAE Pocket','请核查模型登记目录 / Check enrollment folder')
            return 1
        if messagebox.askyesno('CAE Pocket','允许配对设备编辑已登记的装配副本？\nEnable enrolled assembly editing?'):
            extra=['--native-copy']
            files.append('Native CAE')
            if (not bare or (library/'bare18/receipt.json').is_file()) and messagebox.askyesno('CAE Pocket','已逐项核实本轮诊断 INP？选择该文件锁定输入，仍需逐单批准。选否仅编辑。\nPin a reviewed INP for diagnostic submission? No keeps editing only.'):
                import hashlib
                selected=filedialog.askopenfilename(title='选择已核对的本轮输入 / Pin reviewed input',filetypes=[('Abaqus','.inp')])
                if not selected:return 0
                checked=Path(selected)
                if (str(checked).startswith('\\\\') or not checked.is_file() or checked.is_symlink()
                        or checked.suffix.lower()!='.inp' or not 0<checked.stat().st_size<=8000000):
                    messagebox.showerror('CAE Pocket','仅支持本机 INP 副本 / Local INP required')
                    return 1
                extra+=['--study-sha256',hashlib.sha256(checked.read_bytes()).hexdigest()]
    if (not pure or (own and (library/'geometry28').is_dir())) and '--study-sha256' not in extra and messagebox.askyesno('CAE Pocket',
            '允许新建梁壳研究申请逐单审批？请先核查目录中的可信文件。选否仅允许此功能导出。\n'
            'Allow new beam/shell study requests? Inspect trusted inputs first. Each solve still needs approval.',
            default='no'):
        extra.append('--review-studies')
    if not files or len(files)>64:
        messagebox.showerror('CAE Pocket','目录需含 1–64 个 STEP、网格 INP 或 orbit 文件 / Select 1–64 STEP, mesh INP or orbit files')
        return 1
    if not messagebox.askokcancel('CAE Pocket',
            '向已配对设备开放目录中所有支持的文件。每次求解须单独批准。\n'
            'Share supported files with paired devices. Each solve requires approval.\n'+
            str(library)+'\n'+str(len(files))+' files\n'+'\n'.join(files[:10])+('\n…' if len(files)>10 else '')):
        return 0
    ui.destroy()
    work=base/'jobs'
    work.mkdir(exist_ok=True)
    return subprocess.call([sys.executable,'-B','tools/canvas_abc/remote_station.py','--lan','auto',
        '--parts',str(library),'--axial-root',str(work),'--abaqus-bat',str(path),*extra],
        cwd=base,env=dict(os.environ,PYTHONPATH=str(base)))

if __name__=='__main__':sys.exit(main())
