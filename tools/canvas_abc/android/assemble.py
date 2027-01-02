"""Build Android Beta with a caller-supplied signing key. Never generate a release identity."""
import os
import hashlib
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile, ZIP_DEFLATED

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from build import OUT, SOURCE
from fem.bundle import build
from free.cad import attach as include_cad
from pocket_ui import attach_ui


def scanner(fetch=False):
    from urllib.request import urlopen
    files = [
        ('core-3.5.3.jar','https://repo.maven.apache.org/maven2/com/google/zxing/core/3.5.3/core-3.5.3.jar',
         '8d8064c1636fdaef7189dd9055c7d59950a8940a12f2293956446ec3c109fd82'),
        ('zxing-LICENSE','https://raw.githubusercontent.com/zxing/zxing/zxing-3.5.3/LICENSE',
         '3f62881f0566227a24b12e5a754cc79f39aaa94883038e95c94812e1f50af42f')]
    for name,url,digest in files:
        target=OUT/name
        if not target.exists() and not fetch:
            raise ValueError('Prepare ZXing with assemble.py --fetch-scanner')
        body=target.read_bytes() if target.exists() else urlopen(url,timeout=25).read()
        if hashlib.sha256(body).hexdigest()!=digest:
            raise ValueError('ZXing integrity check failed')
        if not target.exists():
            OUT.mkdir(parents=True,exist_ok=True)
            target.write_bytes(body)
    return OUT/files[0][0]


def websocket(fetch=False):
    from urllib.request import urlopen
    target=OUT/'nv-websocket-client-2.14.jar'
    expected='eed0fb6f5ef5db17d087039f1e829cfe827363b2863265258a96f0ed323313b7'
    if fetch and not target.exists():
        body=urlopen('https://repo.maven.apache.org/maven2/com/neovisionaries/'
                     'nv-websocket-client/2.14/'+target.name,timeout=30).read()
        if hashlib.sha256(body).hexdigest()!=expected:
            raise ValueError('WebSocket dependency hash mismatch')
        target.write_bytes(body)
    if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest()!=expected:
        raise ValueError('Prepare verified dependencies with --fetch-scanner')
    return target


def package(*, test_only=False):
    qr=scanner()
    ws=websocket()
    key=Path(os.environ['CAE_POCKET_KEYSTORE']).resolve(strict=True)
    if not key.is_file() or not os.environ.get('CAE_POCKET_STOREPASS'):
        raise ValueError('Set CAE_POCKET_KEYSTORE and CAE_POCKET_STOREPASS')
    build()
    sdk=Path(os.environ['ANDROID_HOME'])
    tools=sdk/'build-tools'/os.environ.get('BUILD_TOOLS','34.0.0')
    jar=sdk/'platforms/android-34/android.jar'
    java=Path(os.environ['JAVA_HOME'])/'bin'
    win=os.name=='nt'
    dest=OUT/('android-test' if test_only else 'android')
    dest.mkdir(exist_ok=True)
    apk=dest/('test-only.apk' if test_only else 'CAE-Pocket-beta.apk')
    env=dict(os.environ,PATH=str(java)+os.pathsep+os.environ['PATH'])
    secret=env.pop('CAE_POCKET_STOREPASS')
    def cmd(*parts):
        child=env
        if len(parts)>1 and parts[1]=='sign':
            child=dict(env,CAE_POCKET_STOREPASS=secret)
        subprocess.run([str(v) for v in parts],check=True,env=child)
    def run(tool,*parts):
        suffix='.bat' if tool in ('d8','apksigner') else '.exe'
        cmd(tools/(tool+(suffix if win else '')),*parts)
    with TemporaryDirectory() as tmp:
        folder=Path(tmp)
        assets=folder/'assets'
        assets.mkdir()
        for name in ['a','b']:
            shutil.copyfile(SOURCE/name/'index.html',assets/(name+'.html'))
        for name in ['three.core.min.js','three.module.min.js','OrbitControls.js','LICENSE']:
            shutil.copyfile(OUT/'three'/name,assets/name)
        with (assets/'LICENSE').open('ab') as f:
            f.write(b'\nZXing core 3.5.3 - Copyright ZXing authors\n'+(OUT/'zxing-LICENSE').read_bytes())
            f.write(b'\nnv-websocket-client 2.14 - Copyright Neo Visionaries Inc. - Apache 2.0 (license above)\n')
        shutil.copyfile(SOURCE/'solid.js',assets/'solid.js')
        html=(OUT/'fem'/'开孔板求解.html').read_text('utf8')
        html=html.replace("script-src 'unsafe-inline'","script-src 'self' 'unsafe-inline'").replace(
            "default-src 'none';","default-src 'none'; frame-src 'self';",1)
        html=html.replace('</style>',(HERE/'phone.css').read_text('utf8')+'</style>',1)
        html=html.replace('\nboot()</script>', '\n'+(HERE/'phone.js').read_text('utf8')+'\n'+(HERE/'review.js').read_text('utf8')+'\n'+(HERE/'conditions.js').read_text('utf8')+'\n'+(HERE/'geo28.js').read_text('utf8')+'\n'+(HERE/'geometry.js').read_text('utf8')+'\n'+(HERE/'general.js').read_text('utf8')+'\n'+(HERE/'assembly.js').read_text('utf8')+'\n'+(HERE/'licensed.js').read_text('utf8')+'\n'+(HERE/'tasks.js').read_text('utf8')+'\n'+(HERE/'ice.js').read_text('utf8')+'\nphoneBoot()\n</script>')
        assert 'phoneBoot()' in html and 'Device.pair' in html
        (assets/'index.html').write_bytes(attach_ui(include_cad(html)).encode())
        res=folder/'res'
        for src,group in [('mark.xml','drawable'),('network.xml','xml')]:
            (res/group).mkdir(parents=True)
            shutil.copyfile(HERE/src,res/group/src)
        run('aapt2','compile','--dir',res,'-o',folder/'res.zip')
        raw=folder/'raw.apk'
        manifest=(HERE/'AndroidManifest.xml').read_text('utf8')
        if test_only:
            manifest=manifest.replace('package="org.caelanes.pocket.beta"', 'package="org.caelanes.pocket.nextqa"')
            manifest=manifest.replace('android:name=".', 'android:name="org.caelanes.pocket.beta.')
        (folder/'AndroidManifest.xml').write_text(manifest,encoding='utf8')
        run('aapt2','link','-I',jar,'--manifest',folder/'AndroidManifest.xml','-A',assets,'-o',raw,folder/'res.zip')
        cmd(java/'javac','--release','8','-encoding','UTF-8','-classpath',os.pathsep.join(map(str,[jar,qr,ws])),'-d',folder,HERE/'Studio.java',HERE/'Scan.java',HERE/'PocketRemote.java')
        run('d8','--min-api','26','--lib',jar,'--output',folder,qr,ws,*sorted(folder.rglob('*.class')))
        with ZipFile(raw,'a',ZIP_DEFLATED) as z:
            z.write(folder/'classes.dex','classes.dex')
        run('zipalign','-f','4',raw,folder/'aligned.apk')
        signed=folder/'signed.apk'
        run('apksigner','sign','--ks',key,'--ks-pass','env:CAE_POCKET_STOREPASS',
            '--v4-signing-enabled','false','--out',signed,folder/'aligned.apk')
        run('apksigner','verify','--verbose','--print-certs',signed)
        run('zipalign','-c','4',signed)
        shutil.copyfile(signed,apk)
    digest=hashlib.sha256(apk.read_bytes()).hexdigest()
    apk.with_suffix('.apk.sha256').write_bytes(f'{digest}  {apk.name}\n'.encode('ascii'))
    print(apk.name,apk.stat().st_size,digest)


if __name__=='__main__':
    if sys.argv[1:]==['--fetch-scanner']:
        scanner(True)
        websocket(True)
    else:
        package()
