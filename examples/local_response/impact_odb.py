"""For the generated impact case only. Run with abaqus python from the job folder."""
import json
from odbAccess import openOdb

odb = openOdb(path="impact.odb", readOnly=True)
try:
    inst = list(odb.rootAssembly.instances.values())[0]
    nodes = sorted([[int(v.label)] + [float(x) for x in v.coordinates] for v in inst.nodes])
    cells = sorted([[int(e.label)] + [int(x) for x in e.connectivity] for e in inst.elements])
    step = odb.steps["IMPACT"]
    samples = []
    contact = []
    for frame in step.frames:
        fields = []
        for key in ("U", "V"):
            values = dict((v.nodeLabel, float(v.data[0])) for v in frame.fieldOutputs[key].values)
            fields.append([values[n[0]] for n in nodes])
        cf = {}
        for key in frame.fieldOutputs.keys():
            if key.startswith(("CNORMF", "CPRESS")):
                cf[key] = [[int(v.nodeLabel), float(v.data[0] if key.startswith("CNORMF") else v.data)]
                           for v in frame.fieldOutputs[key].values]
        contact.append(cf)
        samples.append([float(frame.frameValue)] + fields)
    energy = {}
    for region in step.historyRegions.values():
        for key in ("ALLKE", "ALLIE", "ALLAE", "ETOTAL", "ALLVD", "ALLWK"):
            if key in region.historyOutputs:
                energy[key] = [[float(t), float(x)] for t, x in region.historyOutputs[key].data]
    with open("fields.json", "w") as stream:
        json.dump(dict(nodes=nodes, cells=cells, samples=samples, energy=energy, contact=contact), stream,
                  allow_nan=False)
finally:
    odb.close()
