"""Synthetic inputs only. Create a new authorized fixture folder."""
from pathlib import Path
import sys


def make(folder):
    import gmsh
    folder.mkdir()
    gmsh.initialize([],readConfigFiles=False)
    try:
        gmsh.option.setNumber('General.Terminal',0)
        for name in ['Prism','Bush']:
            gmsh.model.add(name)
            occ=gmsh.model.occ
            if name=='Prism':
                occ.addBox(0,0,0,20,10,10)
            else:
                a=occ.addCylinder(0,0,0,0,0,12,7)
                b=occ.addCylinder(0,0,0,0,0,12,3)
                occ.cut([(3,a)],[(3,b)])
            occ.synchronize()
            gmsh.write(str(folder/(name+'.step')))
    finally:
        gmsh.finalize()
    (folder/'Bridge.inp').write_text("""*Heading
bare two-piece mesh, dimensions in millimetres
*Part,name=Tile
*Node
1,0,0,0
2,10,0,0
3,10,10,0
4,0,10,0
5,0,0,10
6,10,0,10
7,10,10,10
8,0,10,10
*Element,type=C3D8,elset=CORE
1,1,2,3,4,5,6,7,8
*Nset,nset=FOOT
1,2,3,4
*Nset,nset=CAP,generate
5,8,1
*End Part
*Assembly,name=Stack
*Instance,name=LOWER,part=Tile
*End Instance
*Instance,name=UPPER,part=Tile
0,0,10
0,0,0,0,0,1,0
*End Instance
*Nset,nset=RIM,instance=UPPER
5,6,7,8
*End Assembly
""",encoding='ascii')
    (folder/'Wing.inp').write_text("""*Part,name=Wing
*Node
11,0,0,0
14,30,0,0
16,30,10,0
18,0,10,0
*Element,type=S4R,elset=Web
20,11,14,16,18
*Element,type=B31,elset=Strip
30,11,14
*Nset,nset=Support
11,18
*Nset,nset=End
14,16
*End Part
""",encoding='ascii')


if __name__=='__main__':
    make(Path(sys.argv[1]))
