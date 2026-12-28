"""Create a disposable, local example project with a real STEP and a plain dimension sketch."""
from pathlib import Path
import sys
from hashlib import sha256
import json
from uuid import uuid4
from PIL import Image, ImageDraw
from build123d import Box, Cylinder, export_step

sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from desktop import INBOX, key
from model_return import deliver


def create(root):
    ticket=uuid4().hex
    folder=root/ticket
    folder.mkdir(parents=True)
    (root/'active').write_text(ticket,'ascii')
    (folder/'read').touch()
    img=Image.new('RGB',(680,520),'white')
    draw=ImageDraw.Draw(img)
    draw.rectangle((140,60,540,460),outline='#153758',width=4)
    draw.ellipse((320,240,360,280),outline='#153758',width=4)
    draw.text((140,18),'100 x 100 x 5 mm    D = 10 mm',fill='#153758',font_size=22)
    img.save(folder/'drawing.png')
    (folder/'question.txt').write_text('Centered through hole','ascii')
    draft=dict(format='cae-lanes/canvas-1',mode='a',time=1,data=dict(version=1,items=[]))
    (folder/'draft.json').write_text(json.dumps(draft),'ascii')
    hashes={f:sha256((folder/f).read_bytes()).hexdigest() for f in ('question.txt','draft.json','drawing.png')}
    (folder/'ready.json').write_text(json.dumps(hashes),'ascii')
    part=folder/'example.step'
    export_step(Box(100,100,5)-Cylinder(5,20),str(part))
    return deliver(root,ticket,part,'中心开孔板','独立测试几何 · Ø10 mm 中心贯穿孔')


if __name__=='__main__':
    root=INBOX/key(sys.argv[1])
    root.mkdir()
    create(root)
    (root/'port').write_text(str(int(sys.argv[2])),'ascii')
