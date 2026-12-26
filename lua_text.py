"""Conservative parser/editor for literal RP text lists in Lua.

Never evaluates Lua. Saves only modified literal list interiors, preserving the
rest of the file byte-for-byte (as UTF-8 text).
"""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import re
import shutil
from datetime import datetime

@dataclass
class Token:
    """Represent a Lua token with its source-text offsets."""

    kind: str
    value: str
    start: int
    end: int

@dataclass
class Pool:
    """Represent a parsed literal text list and its enclosing source tokens."""

    path: tuple[str, ...]
    opener: Token
    closer: Token
    entries: list[str]
    indent: str
    aliases: tuple[str, ...] = ()  # verified literal aliases, no duplicate editable list

class ParseError(Exception): pass

def lex(src: str) -> list[Token]:
    """Tokenize supported Lua syntax without evaluating it."""
    out = []
    n = len(src)
    i = 0
    while i < n:
        ch = src[i]
        if ch.isspace():
            i += 1; continue
        if src.startswith('--', i):
            if i + 2 < n and src[i+2] == '[':
                m = re.match(r'\[(=*)\[', src[i+2:])
                if m:
                    term = ']' + m.group(1) + ']'
                    j = src.find(term, i + 2 + len(m.group()))
                    if j < 0: raise ParseError('Unclosed long comment')
                    i = j + len(term); continue
            j = src.find('\n', i)
            i = n if j < 0 else j+1
            continue
        if ch in '\"\'':
            start = i; quote = ch; i += 1
            while i < n:
                if src[i] == '\\': i += 2; continue
                if src[i] == quote: i += 1; break
                i += 1
            else: raise ParseError(f'Unclosed string at character {start}')
            out.append(Token('string', src[start:i], start, i)); continue
        if ch == '[':
            m = re.match(r'\[(=*)\[',src[i:])
            if m:
                term = ']' + m.group(1) + ']'
                j = src.find(term, i+len(m.group()))
                if j < 0: raise ParseError('Unclosed long string')
                end=j+len(term)
                out.append(Token('other',src[i:end],i,end)); i=end; continue
        if ch.isalpha() or ch == '_':
            start=i; i+=1
            while i<n and (src[i].isalnum() or src[i]=='_'):i+=1
            out.append(Token('ident',src[start:i],start,i)); continue
        out.append(Token('symbol',ch,i,i+1)); i+=1
    return out

def decode_string(raw: str) -> str:
    """Decode common escapes in a quoted Lua string literal."""
    # Lua string escapes: handle common escapes without interpreting unsafe code.
    body = raw[1:-1]
    d = {'n':'\n','r':'\r','t':'\t','a':'\a','b':'\b','f':'\f','v':'\v','\\':'\\','\"':'\"',"'":"'"}
    def sub(m):
        s=m.group(1)
        if s.isdigit(): return chr(int(s)) if int(s)<=255 else m.group()
        return d.get(s,'\\'+s)
    return re.sub(r'\\(\d{1,3}|.)',sub,body,flags=re.S)

def encode_string(s: str) -> str:
    """Encode text as a double-quoted Lua string literal."""
    return '"' + (s.replace('\\','\\\\').replace('"','\\"').replace('\n','\\n').replace('\r','\\r').replace('\t','\\t')) + '"'


# Explicitly supported source shapes in the suite's authored expansions.
# These paths identify literal source lists, NOT resolved runtime destinations.
_EXTENSION_TABLES = frozenset({
    "individual", "remaining", "racialHunts", "campVoices", "travelAndStudy",
    "ambientVoices", "supplemental", "reflections", "voices", "petLines", "forms",
})
_EXTENSION_SECTIONS = frozenset({
    "texts", "Abilities", "Blessings", "GreaterBlessings", "Seals", "Auras",
    "ambient", "ambientRacial", "ambientRacialExtra", "racial", "generalTexts",
    "raceTexts", "classTexts", "raceClassTexts",
})
_LANGS = frozenset({"deDE", "enUS", "frFR"})

def _extension_pools(src, ts):
    """Conservative source-only discovery, no Lua execution or alias expansion.

    Recognizes selected local literal data tables and standalone add/append/
    extend calls using a declared locale alias. Mixed expressions and ambiguous
    repeated paths are excluded. Never infer a cast key from these source paths.
    """
    n = len(ts)
    result = {}
    ambiguous = set()
    def val(i):
        return ts[i].value if 0 <= i < n else None
    def at_line_start(i):
        line_start = src.rfind("\n", 0, ts[i].start) + 1
        if line_start == 0 and src.startswith("\ufeff"):
            line_start = 1
        return not src[line_start:ts[i].start].strip()
    def ends_statement(i):
        # Reject suffix expressions even across whitespace and comments.
        return i == n or (
            "\n" in src[ts[i-1].end:ts[i].start]
            and ts[i].kind not in {"string", "other"}
            and val(i) not in {
                "and", "or", "+", "-", "*", "/", "%", "^",
                "<", ">", "=", "~", "&", "|", ".", ":", "[", "(", "{",
            }
        )
    def ident(i):
        return 0 <= i < n and ts[i].kind == "ident"
    def dotted(i):
        if not ident(i):
            return (), i
        fields = [val(i)]
        i += 1
        while val(i) == "." and ident(i+1):
            fields.append(val(i+1))
            i += 2
        return tuple(fields), i
    aliases = {}
    alias_declarations = {}
    declarations = {}
    for i in range(n):
        if val(i) != "local" or not ident(i+1) or not at_line_start(i):
            continue
        name = val(i+1)
        declarations[name] = declarations.get(name, 0) + 1
        if name not in ("root", "locale") or val(i+2) != "=":
            continue
        fields, end = dotted(i+3)
        if (len(fields) == 3 and fields[:2] == ("addon", "localeData")
                and fields[2] in _LANGS and ends_statement(end)):
            aliases[name] = fields[1:]
            alias_declarations[name] = i+1
    aliases = {k:v for k,v in aliases.items() if declarations[k] == 1}
    for i, t in enumerate(ts):
        if (t.value not in aliases or t.kind != "ident"
                or i == alias_declarations[t.value] or val(i-1) in (".", ":")):
            continue
        j = i+1
        while val(j) == "," and ident(j+1):
            _, j = dotted(j+1)
            while val(j) == "[" or (val(j) == "." and ident(j+1)):
                if val(j) == ".":
                    j += 2
                else:
                    depth = 1
                    j += 1
                    while j < n and depth:
                        if val(j) == "[":
                            depth += 1
                        elif val(j) == "]":
                            depth -= 1
                        j += 1
        if val(j) == "=" and val(j+1) != "=":
            return {}
    if not aliases or len(set(aliases.values())) != 1:
        return {}
    prefix = next(iter(aliases.values())) + ("extensions",)
    def remember(pool):
        key = pool.path
        if key in result or key in ambiguous:
            result.pop(key, None)
            ambiguous.add(key)
        else:
            result[key] = pool
    def literal(i, path, depth=0):
        """Parse either a strict string array or a strict nested keyed map."""
        if val(i) != "{" or depth > 12:
            raise ValueError("unsupported literal")
        opener = ts[i]
        i += 1
        entries, leaves, keys = [], [], set()
        mode = None
        while val(i) != "}":
            if i >= n:
                raise ValueError("unfinished literal")
            if ts[i].kind == "string":
                if mode == "map":
                    raise ValueError("mixed table")
                mode = "list"
                entries.append(decode_string(val(i)))
                i += 1
            elif ident(i) and val(i+1) == "=":
                if mode == "list" or val(i) in keys:
                    raise ValueError("mixed or duplicate table key")
                mode = "map"
                key = val(i)
                keys.add(key)
                i, found = literal(i+2, path+(key,), depth+1)
                leaves.extend(found)
            else:
                raise ValueError("nonliteral table")
            if val(i) in (",", ";"):
                i += 1
            elif val(i) != "}":
                raise ValueError("missing separator")
        if entries:
            line = src.rfind("\n", 0, opener.start)+1
            indent = re.match(r"[ \t]*", src[line:opener.start]).group()
            leaves.append(Pool(path, opener, ts[i], entries, indent))
        return i+1, leaves
    def list_arg(i, path):
        end, leaves = literal(i, path)
        if any(p.path != path for p in leaves):
            raise ValueError("expected string array")
        return end, leaves
    for i, t in enumerate(ts):
        if t.kind != "ident" or not at_line_start(i):
            continue
        try:
            if (t.value == "local" and val(i+1) in _EXTENSION_TABLES
                    and declarations.get(val(i+1)) == 1 and val(i+2) == "="):
                end, leaves = literal(i+3, prefix+("table", val(i+1)))
                if not ends_statement(end):
                    continue
            elif t.value in ("add", "append", "extend") and val(i+1) == "(":
                fields, j = dotted(i+2)
                if (len(fields) < (2 if t.value == 'extend' else 3) or fields[0] not in aliases
                        or fields[1] not in _EXTENSION_SECTIONS or val(j) != ","):
                    continue
                path = prefix+("call",)+fields[1:]
                j += 1
                if t.value == "extend":
                    if j >= n or ts[j].kind != "string" or val(j+1) != ",":
                        continue
                    key = decode_string(val(j))
                    if not re.fullmatch(r"[A-Z][A-Z0-9_]*", key):
                        continue
                    j, target = list_arg(j+2, path+(key,"ziel"))
                    if val(j) != ",":
                        continue
                    j, group = list_arg(j+1, path+(key,"gruppe"))
                    leaves = target+group
                else:
                    j, leaves = list_arg(j, path)
                    if val(j) == ",":
                        third, j = dotted(j+1)
                        if (t.value != "append" or len(third) < 3
                                or third[0] != fields[0]
                                or third[1:-1] != fields[1:-1]
                                or third[-1] != "ziel"):
                            continue
                if val(j) != ")" or not ends_statement(j+1):
                    continue
            else:
                continue
        except ValueError:
            continue
        for pool in leaves:
            remember(pool)
    return result

def _attach_seal_alias(src, tokens, pools):
    """Recognize only the suite's explicit same-locale Seal of Wisdom alias.

    This is source evidence, not execution or general Lua alias resolution.
    Do not invent a second editable pool or infer aliases from arbitrary code.
    """
    for lang in _LANGS:
        prefix = ("addon", ".", "localeData", ".", lang, ".", "Seals", ".")
        lhs = prefix + ("SEAL_OF_WISDOM",)
        bracket_lhs = prefix[:-1] + ("[",)
        rhs = prefix + ("WISDOM",)
        writes = []
        for i in range(len(tokens)):
            if tuple(t.value for t in tokens[i:i+len(lhs)]) == lhs:
                end = i+len(lhs)
            elif (tuple(t.value for t in tokens[i:i+len(bracket_lhs)]) == bracket_lhs
                  and i+len(bracket_lhs)+1 < len(tokens)
                  and tokens[i+len(bracket_lhs)].kind == "string"
                  and decode_string(tokens[i+len(bracket_lhs)].value) == "SEAL_OF_WISDOM"
                  and tokens[i+len(bracket_lhs)+1].value == "]"):
                end = i+len(bracket_lhs)+2
            else:
                continue
            if end < len(tokens) and tokens[end].value == "=":
                if end+1 < len(tokens) and tokens[end+1].value == "=":
                    continue
                writes.append((i,end))
            elif end < len(tokens) and tokens[end].value == ",":
                j = end
                while j < len(tokens) and tokens[j].value == ",":
                    j += 1
                    if j >= len(tokens) or tokens[j].kind != "ident":
                        break
                    j += 1
                    while (j+1 < len(tokens) and tokens[j].value == "."
                           and tokens[j+1].kind == "ident"):
                        j += 2
                    if j < len(tokens) and tokens[j].value == "=":
                        if j+1 < len(tokens) and tokens[j+1].value == "=":
                            break
                        writes.append((i,end))
                        break
                    if j >= len(tokens) or tokens[j].value != ",":
                        break
        if len(writes) != 1:
            continue
        i,j = writes[0]
        if tuple(t.value for t in tokens[i:j]) != lhs or j >= len(tokens) or tokens[j].value != "=":
            continue
        j += 1
        if tuple(t.value for t in tokens[j:j+len(rhs)]) != rhs:
            continue
        if any(t.kind != ("symbol" if t.value=="." else "ident")
               for t in tokens[i:j-1]+tokens[j:j+len(rhs)]):
            continue
        before = src[src.rfind("\n",0,tokens[i].start)+1:tokens[i].start]
        end = j+len(rhs)
        if before.strip("\ufeff \t") or (end < len(tokens) and (
            "\n" not in src[tokens[end-1].end:tokens[end].start]
            or tokens[end].kind != "ident"
            or tokens[end].value in {"and","or","not"})):
            continue
        # A separate literal destination is not an alias-only source.
        if any(k[:4]==("localeData",lang,"Seals","SEAL_OF_WISDOM") for k in pools):
            continue
        for role in ("gruppe", "ziel"):
            key = ("localeData",lang,"Seals","WISDOM",role)
            if key in pools:
                pools[key].aliases = ("SEAL_OF_WISDOM",)

def parse_pools(src: str, *, rejected_paths: set[tuple[str,...]] | None = None, reject_duplicate_paths: bool = False) -> dict[tuple[str,...],Pool]:
    """Find nonempty literal leaf lists and supported extension source pools.

    Paths omit the leading ``addon``. When supplied, ``rejected_paths`` is
    updated for rejected paths; Lua is never executed. The strict duplicate
    option also rejects conflicting writes and their affected pools.
    """
    ts=lex(src); pools={}; n=len(ts); seen_paths=set(); duplicates=set(); unsafe=set()
    def write(path):
        if path in seen_paths: duplicates.add(path)
        seen_paths.add(path)
    def expression_suffix(idx):
        return idx<n and ts[idx].value in ('.', '[', '(', ':', '+', '-', '*', '/', '%', '^', 'and', 'or')
    def table(idx: int, path: tuple[str,...]):
        if reject_duplicate_paths:
            write(path)
        opener=ts[idx]; idx+=1; entries=[]; children=False; is_literal=True
        while idx<n and ts[idx].value != '}':
            if ts[idx].value in {',',';'}:idx+=1;continue
            key=None
            if idx+1<n and ts[idx].kind=='ident' and ts[idx+1].value=='=':
                key=ts[idx].value;idx+=2
            elif idx+3<n and ts[idx].value=='[' and ts[idx+1].kind=='string' and ts[idx+2].value==']' and ts[idx+3].value=='=':
                key=decode_string(ts[idx+1].value);idx+=4
            elif reject_duplicate_paths and ts[idx].value=='[':
                depth=1; end=idx+1
                while end<n and depth:
                    if ts[end].value=='[': depth+=1
                    elif ts[end].value==']': depth-=1
                    end+=1
                if end<n and ts[end].value=='=':
                    unsafe.add(path)
            if idx>=n:break
            if ts[idx].value=='{':
                children=True
                child=path+((key or f'#{len(entries)}'),)
                idx=table(idx,child)
                if reject_duplicate_paths and expression_suffix(idx):
                    unsafe.add(child)
            elif ts[idx].kind=='string' and key is None:
                entries.append(decode_string(ts[idx].value));idx+=1
            else:
                is_literal=False
                if reject_duplicate_paths and key is not None:
                    write(path+(key,))
                    unsafe.add(path+(key,))
                # Skip expressions up to top-level delimiter/closing brace.
                depth=0
                while idx<n:
                    v=ts[idx].value
                    if depth==0 and v in {',',';','}'}:break
                    if v in {'(','[','{'}:depth+=1
                    elif v in {')',']','}'}:depth=max(0,depth-1)
                    idx+=1
            if idx<n and ts[idx].value in {',',';'}:idx+=1
        if idx>=n:raise ParseError('Unclosed Lua table')
        closer=ts[idx]
        # Only accept literal leaf lists, never arbitrary Lua expressions.
        if entries and not children and is_literal:
            line=src.rfind('\n',0,opener.start)+1
            indent=re.match(r'[ \t]*',src[line:opener.start]).group()
            pools[path]=Pool(path,opener,closer,entries,indent)
        elif entries and not children and rejected_paths is not None:
            rejected_paths.add(path)
        return idx+1
    # Look for top-level literal assignment addon.localeData.<locale>.<name> = {
    # or other addon.* assignment; selected expansion source shapes follow.
    def assignment_path(i):
        if i>=n or ts[i].kind!='ident':
            return None, i
        is_addon=ts[i].value=='addon'
        j=i+1; fields=[]; dynamic=False
        while j<n:
            if j+1<n and ts[j].value=='.' and ts[j+1].kind=='ident':
                if not dynamic: fields.append(ts[j+1].value)
                j+=2
            elif ts[j].value=='[':
                if j+2<n and ts[j+1].kind=='string' and ts[j+2].value==']':
                    if not dynamic: fields.append(decode_string(ts[j+1].value))
                    j+=3
                else:
                    dynamic=True; depth=1; j+=1
                    while j<n and depth:
                        if ts[j].value=='[': depth+=1
                        elif ts[j].value==']': depth-=1
                        j+=1
            else:
                break
        return (tuple(fields), dynamic) if is_addon else (None, dynamic), j
    for i,t in enumerate(ts):
        if t.kind!='ident' or t.value!='addon':continue
        if reject_duplicate_paths:
            if i and (ts[i-1].value==':' or ts[i-1].value=='.' and not (i>1 and ts[i-2].value=='.')):
                continue
            if i>=3 and tuple(token.value for token in ts[i-3:i+5]) == (
                    'local', '_', ',', 'addon', '=', '.', '.', '.'):
                continue
            item,j=assignment_path(i)
            assignments=[item]
            while j<n and ts[j].value==',':
                item,end=assignment_path(j+1)
                if item is None: break
                assignments.append(item); j=end
            if j>=n or ts[j].value!='=' or (j+1<n and ts[j+1].value=='='):
                continue
            for path,dynamic in assignments:
                if path is None: continue
                if len(assignments)==1 and not dynamic and (i==0 or ts[i-1].value!=','):
                    rhs,end=assignment_path(j+1)
                    after=end+3
                    if (rhs==(path,False)
                            and tuple(token.value for token in ts[end:after]) == ('or','{','}')
                            and (after>=n or ts[after].value==';'
                                 or ts[after].kind=='ident' and ts[after].value not in {'and','or'}
                                 and '\n' in src[ts[after-1].end:ts[after].start])):
                        continue
                if len(assignments)==1 and not dynamic and j+1<n and ts[j+1].value=='{':
                    end=table(j+1,path)
                    if expression_suffix(end):
                        unsafe.add(path)
                else:
                    write(path)
                    unsafe.add(path)
            continue
        j=i+1; fields=[]
        while j+1<n and ts[j].value=='.' and ts[j+1].kind=='ident':
            fields.append(ts[j+1].value);j+=2
        if j+1<n and ts[j].value=='=' and ts[j+1].value=='{':
            table(j+1,tuple(fields))
    for key, pool in _extension_pools(src, ts).items():
        if key not in pools:
            pools[key] = pool
    if reject_duplicate_paths:
        conflicts=duplicates | unsafe
        for path in tuple(pools):
            if any(path[:len(conflict)]==conflict or conflict[:len(path)]==path for conflict in conflicts):
                pools.pop(path)
                if rejected_paths is not None: rejected_paths.add(path)
        if rejected_paths is not None:
            rejected_paths.update(conflicts)
    _attach_seal_alias(src, ts, pools)
    return pools

def render_pool(pool:Pool,entries:list[str],newline:str='\n') -> str:
    """Render replacement list contents using the pool's indentation."""
    indent=pool.indent+'    '
    return (newline + ''.join(indent+encode_string(s)+','+newline for s in entries) + pool.indent)

def update_file(path:Path,updates:dict[tuple[str,...],list[str]], backup=True):
    """Validate and write changed literal pools, optionally backing up the file.

    Raises ValueError for missing pools, invalid text, or failed round-tripping.
    Returns True when written and None when the requested contents are unchanged.
    """
    with path.open('r',encoding='utf-8',newline='') as f:src=f.read()
    pools=parse_pools(src)
    missing=set(updates)-set(pools)
    if missing:raise ValueError(f'Pools not found: {missing}')
    nl='\r\n' if '\r\n' in src else '\n'
    patches=[]
    for key,entries in updates.items():
        pool=pools[key]
        if entries == pool.entries:
            continue  # No-op edits must preserve original Lua bytes and formatting.
        if not entries: raise ValueError(f'Pool {key} cannot be empty')
        for e in entries:
            if not isinstance(e,str) or not e.strip():raise ValueError(f'Empty text in {key}')
            if len(key)>2 and key[2]=="extensions" and (len(e.encode("utf-8"))>255 or re.search(r"[\x00-\x1f\x7f|]",e)):
                raise ValueError(f'Unsupported chat text in {key}')
            if e.startswith('*') != e.endswith('*'):raise ValueError(f'Unbalanced emote stars in {key}: {e}')
            if '%' in re.sub(r'%(?:%|s|p)', '', e):raise ValueError(f'Invalid placeholder in {key}: {e}')
        patches.append((pool.opener.end,pool.closer.start,render_pool(pool,entries,nl)))
    dst=src
    for a,b,replacement in sorted(patches,reverse=True):dst=dst[:a]+replacement+dst[b:]
    # Always reparse before writing
    check=parse_pools(dst)
    for k,v in updates.items():
        if k not in check or check[k].entries!=v:raise ValueError(f'Round-trip failed: {k}')
    if dst==src:return None
    if backup:
        backup_name=path.with_suffix(path.suffix+'.'+datetime.now().strftime('%Y%m%d-%H%M%S-%f')+'.bak')
        shutil.copy2(path,backup_name)
    with path.open('w',encoding='utf-8',newline='') as f:f.write(dst)
    return True

def validate_file(path:Path):
    """Return parsed pools and text-format problems, not a full Lua syntax check."""
    with path.open(encoding='utf-8',newline='') as f:src=f.read()
    pools=parse_pools(src); problems=[]
    for key,pool in pools.items():
        for i,s in enumerate(pool.entries,1):
            if not s.strip():problems.append((key,i,'Empty text'))
            if s.startswith('*') != s.endswith('*'):problems.append((key,i,'Unbalanced *...*'))
            if '%' in re.sub(r'%(?:%|s|p)', '', s):problems.append((key,i,'Unsupported % placeholder'))
    return pools,problems
