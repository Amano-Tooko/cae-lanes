"""Build the self-contained, import-free Wasm module with Zig's Clang."""
from pathlib import Path
import os, shutil, subprocess
HERE=Path(__file__).resolve().parent
OUT=HERE.parents[2]/'build/abc/fem'

def compile_wasm(src=HERE/'plane.c',target='plane.wasm'):
    OUT.mkdir(parents=True,exist_ok=True)
    zig=shutil.which('zig') or OUT.parent/'wasmtool/ziglang'/('zig.exe' if os.name=='nt' else 'zig')
    env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(OUT/'cache'),ZIG_LOCAL_CACHE_DIR=str(OUT/'local'))
    subprocess.run([str(zig),'cc','-target','wasm32-freestanding','-mcpu=baseline+bulk_memory',
                    '-O3','-fno-fast-math','-nostdlib','-Wl,--no-entry','-Wl,--strip-all',
                    '-o',str(OUT/target),str(src)],
                   env=env,check=True)
    print('WASM bytes', (OUT/target).stat().st_size)

if __name__=='__main__':
    compile_wasm()
    compile_wasm(HERE.parent/'free'/'band.c','band.wasm')
