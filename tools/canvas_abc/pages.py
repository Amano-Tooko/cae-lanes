"""Assemble the viewer and Pocket. Statistics are absent unless explicitly requested."""
import argparse
from pathlib import Path
import shutil
from build import ROOT, OUT, SOURCE
from fem.bundle import build
from free.cad import attach
from pocket_metrics import instrument, public_id

def stage(dest, umami_id=None):
    static=ROOT/'viewer_demo'
    assets={'index.html','style.css','app.js','render.js','catalog.js','icon.svg','linear0.js','nl0.js'}
    assets.update('beam%d.js'%i for i in range(5))
    assets.update('plate%d%s.js'%(i,ip) for i in range(7) for ip in ('','ip'))
    if set(p.name for p in static.iterdir())!=assets:
        raise ValueError('Review the public viewer asset allowlist')
    html=attach(build())
    if 'id="cad-occ' in html or 'window.volumeSession=' in html:
        raise ValueError('Unexpected STEP binary or workstation token in public build')
    guide=(SOURCE/'pocket.html').read_text('utf8')
    html=html.replace('<p class="projectIntro">',guide+'<p class="projectIntro">',1)
    html=html.replace('<title>CAE 工程台 | cae-lanes</title>',
                      '<title>CAE Pocket · 浏览器试算</title><meta name="referrer" content="no-referrer">')
    html=html.replace('</body>','''<script>
    document.getElementById("trial-bar").onclick=()=>document.getElementById("sv-example").click()
    document.getElementById("trial-plate").onclick=()=>document.getElementById("sample").click()
    </script></body>''',1)
    assert html.count('id="trial-bar"')==1 and "default-src 'none'" in html and 'connect-src' not in html
    if umami_id is not None:
        html=instrument(html,umami_id)
    dest.mkdir(parents=True,exist_ok=False)
    for name in sorted(assets):
        if (static/name).is_symlink():raise ValueError(name)
        shutil.copyfile(static/name,dest/name)
    (dest/'pocket').mkdir()
    (dest/'pocket/index.html').write_bytes(html.encode())
    print('Pages:', dest, 'Pocket HTML bytes:',len(html.encode()))

if __name__=='__main__':
    cli=argparse.ArgumentParser()
    cli.add_argument('--out',type=Path,default=OUT.parent/'pages')
    cli.add_argument('--umami-id',type=public_id,help='Pages only: public Umami Cloud website UUID')
    args=cli.parse_args()
    stage(args.out,args.umami_id)
