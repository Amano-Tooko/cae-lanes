"""Build a standalone workstation kit. Only explicitly listed source files and public examples."""
import argparse
from pathlib import Path
from hashlib import sha256
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]

STATION="""remote_station remote_wire remote_ice desktop station build model_return prepare_three
sol101 native_axial verify_native read_axial_odb joint joint_odb multi assembly_inventory assembly_mesh
assembly_copy registered_analysis registered_odb registered_results support_history native_review09 reference_proof region_audit09 cae_inspect09 edge_review14 cae_edge14 review21 atlas22 laminate23 atlas_odb22 mechanics22 mesh_start cae_example26 assembly28 mixed_atlas partition25 four26 resource27 atlas_odb27 study28 regional30 support29 topology27 mixed_pages mixed_run29 mixed_odb29 shell_run29 shell_odb29 shell_recovery29 static29 frames29 deck28 sample28 cae_geo28 cae_parts29 pure_geo cae_geometry27 geometry_sample bare18 cae_bare18 quality18
general study20 condition_studio condition_readback general_constraints general_copy general_deck general_geometry general_import general_join
general_odb general_series general_static general_survey series_graph space_graph orbit_geometry
fem/channel fem/quest_gateway fem/service fem/workstation solid/bridge solid/volume solid/coupled"""
LIB="__init__ config nastran nastran_results cantilever plate comsol comsol3d abaqus view3d calculix cad_build"
DEP="""numpy>=2.1,<3
scipy>=1.15,<2
h5py>=3.12,<4
qrcode[pil]>=8,<9
cryptography>=46,<52
websockets>=15,<17
gmsh>=4.13,<5
"""
INSTALL=r"""@echo off
setlocal
cd /d "%~dp0"
if not exist ".work" mkdir .work
set "TEMP=%CD%\.work"
set "TMP=%TEMP%"
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto fail
.venv\Scripts\python.exe -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -r requirements.txt
if errorlevel 1 goto fail
.venv\Scripts\python.exe -B preflight.py
if errorlevel 1 goto fail
echo Ready. See WORKSTATION.md. Pure geometry: geometry.cmd or geometry28.cmd. Native mesh: mesh.cmd. Station: start.cmd or abaqus.cmd.
pause
exit /b 0
:fail
echo Check Python 3.11-3.13 x64 and network access. Installation incomplete.
pause
exit /b 1
"""
START=r"""@echo off
setlocal
cd /d "%~dp0"
if not exist ".work" mkdir .work
set "TEMP=%CD%\.work"
set "TMP=%TEMP%"
if not exist ".venv\Scripts\python.exe" (
 echo Run install.cmd first.
 pause
 exit /b 1
)
set "PYTHONPATH=%CD%"
set "PYTHONNOUSERSITE=1"
"""
PREFLIGHT="""from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent/'tools/canvas_abc'))
import tkinter, qrcode, cryptography, gmsh, websockets
from remote_station import desktop
from general_geometry import Catalog
from orbit_geometry import candidate
import assembly_copy, native_axial
base=Path(__file__).resolve().parent
db=Catalog(base/'examples/pocket-workstation')
if db.errors or len(db.orbits)!=1 or not desktop.PAGE.is_file():
    raise RuntimeError('Check extracted kit and public sample')
src=next(iter(db.orbits))
raw,view,check=candidate(db.decks[src][0].read_bytes(),dict(skin=1.1,brace=1.65,root='support',seed=2))
if not check['eligible'] or view['info']['counts'][0]!=96:
    raise RuntimeError('Sample preflight failed')
print('Pocket · library OK. Solver availability and license not checked.')
"""
def package(target):
    files={}
    def add(name,body):
        if name in files:raise ValueError(name)
        files[name]=body
    def copy(name,to=None):
        path=ROOT/name
        if path.is_symlink() or not path.is_file():raise ValueError(name)
        add(to or name,path.read_bytes())
    for f in STATION.split():copy('tools/canvas_abc/'+f+'.py')
    for f in LIB.split():copy('cae_lanes/'+f+'.py')
    for f in 'Axial.java desktop.js result.css result.js solid.js relay/requirements.txt relay/ice-requirements.txt'.split():
        copy('tools/canvas_abc/'+f)
    for f in ['LICENSE','DEPENDENCIES.md','examples/pocket-workstation/FinBlank.inp','examples/pocket-workstation/Orbit.orbit','examples/pocket-workstation/Bridge.inp',
              'examples/pocket-workstation/Wing.inp','examples/pocket-workstation/Angle.inp','build/abc/机械画布.html','build/abc/cad04/CAE工程台.html']:
        copy(f)
    for f in ['three.module.min.js','three.core.min.js','OrbitControls.js','LICENSE']:
        copy('build/abc/three/'+f)
    copy('docs/pocket/WORKSTATION.md','WORKSTATION.md')
    copy('docs/pocket/GEOMETRY28.md','GEOMETRY28.md')
    copy('docs/pocket/GEOMETRY27.md','GEOMETRY27.md')
    copy('tools/canvas_abc/BARE18.md','BARE18.md')
    copy('tools/canvas_abc/CONDITIONS19.md','CONDITIONS19.md')
    copy('tools/canvas_abc/STUDIES20.md','STUDIES20.md')
    add('requirements.txt',DEP.encode())
    add('preflight.py',PREFLIGHT.encode())
    for name,script in [('install',INSTALL),('start',START+r""".venv\Scripts\python.exe -B tools\canvas_abc\remote_station.py --lan auto
if errorlevel 1 pause
"""),('review21',START+r""".venv\Scripts\python.exe -B tools\canvas_abc\review21.py
pause
"""),('support29',START+r""".venv\Scripts\python.exe -B tools\canvas_abc\support29.py
pause
"""),('geometry28',START+r""".venv\Scripts\python.exe -B tools\canvas_abc\assembly28.py
set "GEO_EXIT=%ERRORLEVEL%"
pause
exit /b %GEO_EXIT%
"""),('geometry',START+r""".venv\Scripts\python.exe -B tools\canvas_abc\pure_geo.py
set "GEO_EXIT=%ERRORLEVEL%"
pause
exit /b %GEO_EXIT%
"""),('mesh',START+r""".venv\Scripts\python.exe -B tools\canvas_abc\mesh_start.py
set "MESH_EXIT=%ERRORLEVEL%"
pause
exit /b %MESH_EXIT%
"""),('enroll',START+r""".venv\Scripts\python.exe -B launch_abaqus.py --enroll
if errorlevel 1 pause
"""),('abaqus',START+r"""if not exist "jobs" mkdir jobs
.venv\Scripts\python.exe -B launch_abaqus.py
if errorlevel 1 pause
""")]:
        add(name+'.cmd',script.replace('\n','\r\n').encode('ascii'))
    copy('tools/canvas_abc/launch_abaqus.py','launch_abaqus.py')
    with ZipFile(target,'x') as z:
        for name,body in sorted(files.items()):
            z.writestr(ZipInfo('CAE-Pocket/'+name),body,compress_type=ZIP_DEFLATED,compresslevel=9)
    digest=sha256(target.read_bytes()).hexdigest()
    target.with_suffix('.zip.sha256').write_bytes((digest+'  '+target.name+'\n').encode())
    print(target.name,len(files),target.stat().st_size,digest)

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('out',type=Path)
    package(parser.parse_args().out)
