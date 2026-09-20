# -*- coding: utf-8 -*-
import enum

# ----------------------------- Protein -----------------------------
AA_ORDER = "ACDEFGHIKLMNPQRSTVWY"
AA_TO_IDX = {aa: i for i, aa in enumerate(AA_ORDER)}
AA_UNK = 20
AA_PAD = 21
NUM_AA_TYPES = 22

AA3_TO_1 = {
    "ALA":"A","ARG":"R","ASN":"N","ASP":"D","CYS":"C",
    "GLN":"Q","GLU":"E","GLY":"G","HIS":"H","ILE":"I",
    "LEU":"L","LYS":"K","MET":"M","PHE":"F","PRO":"P",
    "SER":"S","THR":"T","TRP":"W","TYR":"Y","VAL":"V",
    "SEC":"C","PYL":"K","MSE":"M",
    "HSD":"H","HSE":"H","HSP":"H",
}

# Rich fixed-size residue geometry. All residues still remain ONE graph node.
# The extra points enrich geometry without turning every atom into a node.
class ProtPoint(enum.IntEnum):
    N          = 0
    CA         = 1
    C          = 2
    O          = 3
    CB         = 4
    SC_CENTER  = 5
    SC_FUNC1   = 6
    SC_FUNC2   = 7

# Backward-compatible alias used by some code.
BBHeavyAtom = ProtPoint
NUM_PROT_POINTS = 8
NUM_PROT_ATOMS = NUM_PROT_POINTS
PROT_BASIC_ATOMS = ["N", "CA", "C", "O", "CB"]

CHI_DEFS = {
    "ARG":[("N","CA","CB","CG"),("CA","CB","CG","CD"),("CB","CG","CD","NE"),("CG","CD","NE","CZ")],
    "ASN":[("N","CA","CB","CG"),("CA","CB","CG","OD1")],
    "ASP":[("N","CA","CB","CG"),("CA","CB","CG","OD1")],
    "CYS":[("N","CA","CB","SG")],
    "GLN":[("N","CA","CB","CG"),("CA","CB","CG","CD"),("CB","CG","CD","OE1")],
    "GLU":[("N","CA","CB","CG"),("CA","CB","CG","CD"),("CB","CG","CD","OE1")],
    "HIS":[("N","CA","CB","CG"),("CA","CB","CG","ND1")],
    "HSD":[("N","CA","CB","CG"),("CA","CB","CG","ND1")],
    "HSE":[("N","CA","CB","CG"),("CA","CB","CG","ND1")],
    "HSP":[("N","CA","CB","CG"),("CA","CB","CG","ND1")],
    "ILE":[("N","CA","CB","CG1"),("CA","CB","CG1","CD1")],
    "LEU":[("N","CA","CB","CG"),("CA","CB","CG","CD1")],
    "LYS":[("N","CA","CB","CG"),("CA","CB","CG","CD"),("CB","CG","CD","CE"),("CG","CD","CE","NZ")],
    "MET":[("N","CA","CB","CG"),("CA","CB","CG","SD"),("CB","CG","SD","CE")],
    "MSE":[("N","CA","CB","CG"),("CA","CB","CG","SD"),("CB","CG","SD","CE")],
    "PHE":[("N","CA","CB","CG"),("CA","CB","CG","CD1")],
    "PRO":[("N","CA","CB","CG"),("CA","CB","CG","CD")],
    "SER":[("N","CA","CB","OG")],
    "THR":[("N","CA","CB","OG1")],
    "TRP":[("N","CA","CB","CG"),("CA","CB","CG","CD1")],
    "TYR":[("N","CA","CB","CG"),("CA","CB","CG","CD1")],
    "VAL":[("N","CA","CB","CG1")],
}

# Up to two chemically meaningful distal/function points per residue.
# Each tuple is averaged, so a charged/aromatic group can be represented as a group center.
SIDECHAIN_FUNCTIONAL_GROUPS = {
    "ALA": [("CB",), ()],
    "ARG": [("NH1",), ("NH2",)],
    "ASN": [("OD1",), ("ND2",)],
    "ASP": [("OD1",), ("OD2",)],
    "CYS": [("SG",), ()],
    "GLN": [("OE1",), ("NE2",)],
    "GLU": [("OE1",), ("OE2",)],
    "GLY": [(), ()],
    "HIS": [("CG","ND1","CD2","CE1","NE2"), ("ND1","NE2")],
    "HSD": [("CG","ND1","CD2","CE1","NE2"), ("ND1","NE2")],
    "HSE": [("CG","ND1","CD2","CE1","NE2"), ("ND1","NE2")],
    "HSP": [("CG","ND1","CD2","CE1","NE2"), ("ND1","NE2")],
    "ILE": [("CD1",), ("CG2",)],
    "LEU": [("CD1",), ("CD2",)],
    "LYS": [("NZ",), ()],
    "MET": [("CE",), ("SD",)],
    "MSE": [("CE",), ("SD",)],
    "PHE": [("CG","CD1","CD2","CE1","CE2","CZ"), ("CZ",)],
    "PRO": [("CG","CD"), ("CD",)],
    "SER": [("OG",), ()],
    "THR": [("OG1",), ("CG2",)],
    "TRP": [("CG","CD1","CD2","NE1","CE2","CE3","CZ2","CZ3","CH2"), ("NE1",)],
    "TYR": [("CG","CD1","CD2","CE1","CE2","CZ"), ("OH",)],
    "VAL": [("CG1",), ("CG2",)],
}

AROMATIC_NORMAL_ATOMS = {
    "PHE": ("CG","CD1","CD2"),
    "TYR": ("CG","CD1","CD2"),
    "TRP": ("CG","CD1","CD2"),
    "HIS": ("CG","ND1","CD2"),
    "HSD": ("CG","ND1","CD2"),
    "HSE": ("CG","ND1","CD2"),
    "HSP": ("CG","ND1","CD2"),
}

PROTEIN_BACKBONE_NAMES = {"N","CA","C","O","OXT"}

# ------------------------------- RNA -------------------------------
class NT(enum.IntEnum):
    A = 0
    U = 1
    G = 2
    C = 3
    T = 4
    X = 5

NUM_NT_TYPES = 6
NUM_TORSION = 7
RNA_TOKEN = {"A":0, "U":1, "G":2, "C":3, "T":4, "X":5}
RNA_NAMES = {
    "A":"A","RA":"A","ADE":"A","1MA":"A","MIA":"A",
    "U":"U","RU":"U","URA":"U","URI":"U","PSU":"U","H2U":"U","5MU":"U",
    "G":"G","RG":"G","GUA":"G","OMG":"G","1MG":"G","2MG":"G","7MG":"G","M2G":"G",
    "C":"C","RC":"C","CYT":"C","5MC":"C","OMC":"C",
    "T":"T","DT":"T","THY":"T",
}

# Rich nucleotide geometry: phosphate oxygens + sugar/base + base recognition edge.
class RNAPoint(enum.IntEnum):
    P           = 0
    OP1         = 1
    OP2         = 2
    C4          = 3
    C1          = 4
    N           = 5
    BASE_CENTER = 6
    BASE_EDGE   = 7

RNABead = RNAPoint
NUM_RNA_POINTS = 8
NUM_RNA_BEADS = NUM_RNA_POINTS
RNA_ANCHOR = RNAPoint.C4

RNA_BASE_ATOMS = {
    "A": ("N9","C8","N7","C5","C6","N6","N1","C2","N3","C4"),
    "G": ("N9","C8","N7","C5","C6","O6","N1","C2","N2","N3","C4"),
    "C": ("N1","C2","O2","N3","C4","N4","C5","C6"),
    "U": ("N1","C2","O2","N3","C4","O4","C5","C6"),
    "T": ("N1","C2","O2","N3","C4","O4","C5","C6","C7"),
}
RNA_BASE_EDGE_ATOMS = {
    "A": ("N1","N6"),
    "G": ("O6","N1","N2"),
    "C": ("O2","N3","N4"),
    "U": ("O2","N3","O4"),
    "T": ("O2","N3","O4"),
}
# Ordered triples give a deterministic base-plane normal sign.
RNA_BASE_NORMAL_ATOMS = {
    "A": ("N9","C4","C8"),
    "G": ("N9","C4","C8"),
    "C": ("N1","C2","C6"),
    "U": ("N1","C2","C6"),
    "T": ("N1","C2","C6"),
}
