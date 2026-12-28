"""Bulk Data inventory. A known name does not imply full semantic validation."""
from collections import Counter, defaultdict

from .nastran_bdf import _block_data_fields, _card_blocks, card_name

# Common MSC 2020 structural entries and names encountered in its installed demo decks.
_GROUPS = {
    "geometry": """GRID GRDSET GRIDB GRIDG GRIDMOD GRIDU EGRID SPOINT EPOINT SEQGP
        CORD1R CORD1C CORD1S CORD2R CORD2C CORD2S CORD3G RINGAX RINGFL POINT""",
    "elements": """CBAR CBARAO CBEAM CBEAM3 CBEND CBUSH CBUSH1D CBUSH2D CCONEAX
        CDAMP1 CDAMP2 CDAMP3 CDAMP4 CDAMP5 CELAS1 CELAS2 CELAS3 CELAS4 CFLUID2 CFLUID3
        CFLUID4 CGAP CGEN CHEXA CMASS1 CMASS2 CMASS3 CMASS4 CONM1 CONM2 CONROD CPENTA
        CPYRAM CQUAD CQUAD4 CQUAD8 CQUADR CROD CSHEAR CTETRA CTRIA3 CTRIA6 CTRIAR
        CTRIAX CTRIAX6 CTUBE CVISC GENEL PLOTEL RBAR RBAR1 RBE1 RBE2 RBE3 RROD RSPLINE RSSCON""",
    "properties": """BAROR BEAMOR PBAR PBARL PBARN1 PBEAM PBEAML PBEND PBUSH PBUSH1D
        PCOMP PCOMPG PCONEAX PDAMP PELAS PGAP PGEN PLPLANE PLSOLID PMASS PROD PSHEAR
        PSHELL PSOLID PTUBE PVISC PSHLN1 PSLDN1 PELAST PBUSHT""",
    "materials": """MAT1 MAT2 MAT3 MAT4 MAT5 MAT8 MAT9 MAT10 MAT11 MATHP MATHE
        MATS1 MATT1 MATT2 MATT3 MATT4 MATT5 MATT8 MATT9""",
    "constraints": """ASET ASET1 BSET BSET1 CSET CSET1 QSET QSET1 USET USET1 MPC MPCADD
        OMIT OMIT1 SPC SPC1 SPCADD SPCD SPCG SPCAX SUPORT SUPORT1 SEQSET1 SESET SET1 SET3""",
    "loads": """CLOAD DAREA DEFORM DELAY DLOAD DPHASE FORCE FORCE1 FORCE2 FORCEAX GRAV
        LOAD LOADCYH LSEQ MOMENT MOMENT1 MOMENT2 PLOAD PLOAD1 PLOAD2 PLOAD4 PLOADX PLOADX1
        RFORCE RLOAD1 RLOAD2 SLOAD TEMP TEMPD TEMPP1 TEMPRB TLOAD1 TLOAD2 ACCEL ACCEL1""",
    "analysis": """PARAM MDLPRM EIGB EIGC EIGR EIGRL FREQ FREQ1 FREQ2 FREQ3 FREQ4 FREQ5
        NLPARM NLSTEP NLMOPTS NOLIN1 NOLIN2 NOLIN3 NOLIN4 TABDMP1 TABLED1 TABLED2 TABLED3
        TABLED4 TABLEM1 TABLEM2 TABLEM3 TABLEM4 TABLES1 TF TIC TSTEP TSTEPNL DMI DMIG DTI
        BCBDPRP BCBODY BCBODY1 BCONP BCTABLE BCTSET BCPARA BCONPRG BCTPARA BSURF BFRIC
        DESVAR DRESP1 DRESP2 DCONSTR DVPREL1 DVMREL1 DOPTPRM DEQATN""",
    "other": """ADAPT AERO AEROS AXIC AXIF BDYLIST CAERO1 CAERO2 CAERO3 CAERO4 CAERO5
        CHBDYG CHBDYP CLEAR CONV CYAX CYJOIN CYSYM ELIST EQUIV FEFACE FLFACT FLSYM FLUTTER
        FREEPT FSLIST GMBNDS GMINTS MESHOPT MFLUID MKAERO1 MKAERO2 OUTPUT OUTRCV PAERO1
        PAERO4 PCONV PHBDY PINTS PLOTOPT PRESPT PVAL QVOL RADCAV RADLST RADM RADMTX RADSET
        RTRPLT SPLINE1 SPLINE2 TRIM VIEW XYPLOT""",
}
GROUP = {name: group for group, names in _GROUPS.items() for name in names.split()}
# Only mandatory corner nodes. Higher-order midside positions may be blank.
CORNERS = {k: size for size, names in (
    (2, "CBAR CBEAM CROD CTUBE"), (3, "CTRIA3 CTRIA6 CTRIAR"),
    (4, "CQUAD4 CQUAD8 CQUADR CSHEAR CTETRA"), (5, "CPYRAM"),
    (6, "CPENTA"), (8, "CHEXA")) for k in names.split()}


def inventory(lines):
    counts, groups = Counter(), Counter()
    defined, refs = defaultdict(set), defaultdict(set)
    issues = []
    for block in _card_blocks(lines):
        name = card_name(block[0])
        if name == "ENDDATA":
            break
        if not name:
            continue
        group = GROUP.get(name, "unclassified")
        counts[name] += 1
        groups[group] += 1
        fields = _block_data_fields(block)
        key = fields[0] if fields else ""
        if name == "GRID" or group in ("properties", "materials"):
            table = name if name == "GRID" else group
            if key in defined[table] and name == "GRID":
                issues.append(f"Duplicate GRID {key}")
            defined[table].add(key)
        if name in CORNERS:
            if key in defined["elements"]:
                issues.append(f"Duplicate element {key}")
            defined["elements"].add(key)
            nodes = fields[2:2+CORNERS[name]]
            if len(nodes) < CORNERS[name] or not all(nodes) or len(set(nodes)) != len(nodes):
                issues.append(f"{name} {key}: missing or repeated corner")
            refs["GRID"].update(nodes)
            if len(fields) > 1:
                refs["properties"].add(fields[1] or key)
        if name in {"PSHELL", "PSOLID", "PROD", "PTUBE", "PBAR", "PBEAM"}:
            for pos in ((1, 3, 5, 10) if name == "PSHELL" else (1,)):
                if pos < len(fields) and fields[pos].isdigit() and int(fields[pos]):
                    refs["materials"].add(fields[pos])
        if name in {"FORCE", "MOMENT", "CONM2"} and len(fields) > 1:
            refs["GRID"].add(fields[1])
    return dict(cardCounts=dict(counts), cardGroups=dict(groups),
                unclassified=sorted(counts.keys()-GROUP.keys()), issues=issues,
                missingReferences={k: sorted(v-defined[k]-{""}) for k,v in refs.items()
                                   if v-defined[k]-{""}})
