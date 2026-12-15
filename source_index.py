"""Reviewed semantic source associations, not a Lua interpreter.

Only known shapes of the suite are associated. The original source path remains
the edit identity. Associations never add spell candidates or runtime counts.
"""
from pathlib import Path
from dataclasses import dataclass
import re

_KEY = re.compile(r"[A-Z][A-Z0-9_]*\Z")
_PALADIN = {"Abilities","Blessings","GreaterBlessings","Auras","Seals"}
_TABLES = {
    ("JaegerRP","VoicesExpansion.lua","individual"),
    ("JaegerRP","VoicesExpansion.lua","remaining"),
    ("HexerRP","VoicesExpansion.lua","individual"),
    ("KriegerRP","VoicesExpansion.lua","individual"),
    ("MagierRP","VoicesExpansion.lua","travelAndStudy"),
    ("PriesterRP","VoicesExpansion.lua","supplemental"),
    ("DruidenRP","Expansion.lua","voices"),
}
_CLASSES = {"JaegerRP","HexerRP","KriegerRP","MagierRP","PriesterRP",
            "DruidenRP","PaladinRP","SchurkenRP","SchamanenRP"}

@dataclass(frozen=True)
class Association:
    key: str
    role: str

def _paladin_key(section, key):
    if section == "GreaterBlessings" and not key.startswith("GREATER_"):
        return "GREATER_"+key
    if section == "Seals" and key == "WISDOM":
        return "SEAL_OF_WISDOM"
    return key

def association(path, key, pool):
    """Return a reviewed association for one source pool, or None.

    Mapping labels indicate expected source purpose. They do not prove that a
    given client executes the corresponding Lua branch.
    """
    path=Path(path)
    if len(path.parts)<4 or path.parent.parent.name!="locales":
        return None
    addon=path.parent.parent.parent.name
    if addon not in _CLASSES or tuple(key[:2])!=("localeData",path.parent.name):
        return None
    section=key[2] if len(key)>2 else ""
    if section=="extensions":
        tail=tuple(key[3:])
        if not tail:
            return None
        kind,*parts=tail
        if kind=="call":
            if len(parts)==3 and parts[0]=="texts" and parts[2] in {"gruppe","ziel"}:
                name,role=parts[1],"Erweiterung / "+parts[2]
            elif len(parts)==4 and parts[0]=="racial" and parts[3] in {"gruppe","ziel"}:
                name,role=parts[2],"Erweiterung / "+parts[1]+" / "+parts[3]
            elif addon=="PaladinRP" and len(parts)==3 and parts[0] in _PALADIN and parts[2] in {"gruppe","ziel"}:
                name,role=_paladin_key(parts[0],parts[1]),"Erweiterung / "+parts[0]+" / "+parts[2]
            else:
                return None
        elif kind=="table":
            if len(parts)==2 and (addon,path.name,parts[0]) in _TABLES:
                name,role=parts[1],"Erweiterung / gemeinsame Quellliste"
            elif addon=="PaladinRP" and path.name=="Expansion.lua" and len(parts)==3 and parts[0]=="voices" and parts[1] in _PALADIN:
                name,role=_paladin_key(parts[1],parts[2]),"Erweiterung / "+parts[1]
            elif addon=="DruidenRP" and path.name=="Expansion.lua" and len(parts)==3 and parts[0]=="forms":
                name,role=parts[2],"Erweiterung / "+parts[1]+" / Gestalt"
            elif addon=="JaegerRP" and path.name=="VoicesExpansion.lua" and len(parts)==3 and parts[0]=="racialHunts" and parts[2] in {"CALL_PET","MEND_PET","AIMED_SHOT"}:
                name,role=parts[2],"Erweiterung / "+parts[1]
            else:
                return None
        else:
            return None
    elif section=="texts" and path.name=="Texts.lua" and len(key)==5 and key[4] in {"gruppe","ziel"}:
        name,role=key[3],"Basis / "+key[4]
    elif addon=="PaladinRP" and section in _PALADIN and path.stem==section and len(key)==5 and key[4] in {"gruppe","ziel"}:
        name=key[3]
        if section=="Seals" and name=="WISDOM" and "SEAL_OF_WISDOM" not in getattr(pool,"aliases",()):
            # Do not conflate an old seal pool without the explicit alias with the blessing.
            return None
        name,role=_paladin_key(section,name),"Basis / "+section+" / "+key[4]
        if getattr(pool,"aliases",()):
            role+=" (Alias)"
    elif section.casefold()=="racial" and path.name=="Racial.lua" and len(key) in (5,6):
        name=key[4]
        role="Basis / "+key[3]+(" / "+key[5] if len(key)==6 else "")
    else:
        return None
    return Association(name,role) if _KEY.fullmatch(name) else None

def source_index(files):
    """Index by (addon, ability) without combining or duplicating text lists."""
    index={}
    for path,pools in files.items():
        path=Path(path)
        for key,pool in pools.items():
            item=association(path,key,pool)
            if item is not None:
                index.setdefault((path.parent.parent.parent.name,item.key),[]).append((path,key,item.role))
    return {k:tuple(sorted(v)) for k,v in index.items()}
