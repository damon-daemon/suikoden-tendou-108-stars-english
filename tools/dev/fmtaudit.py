"""Audit of the sprintf formats that are not translated strings ("%-6s %-8s", "%s" ...): fmtlimit only
checks tl/progstr entries, but a bare format gets longer English arguments too. Prints every constant
format with a %s whose target buffer is smaller than its longest output with 16-byte names (OVER) or
unknown (?). Known and handled: the map banner (menus.IMM), the fight HUD names, the save header
(progstr.SPLIT); SL "bu%1d%1d:%s" takes the constant file name; WAR 801043e8 / 801044d0 copy labels.
usage: python3 tools/dev/fmtaudit.py"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
import progstr, fmtlimit
cimgs=progstr.images({t: bytearray(b) for t,b in progstr.clean_files().items()})
tag={i.tag:i for i in cimgs}
tl=progstr.resolved(progstr.load_tl(), progstr.survey(cimgs))
lims=fmtlimit.limits(cimgs)
for key,sites in sorted(lims.items()):
    if key in tl: continue
    t,va=progstr.parse_key(key)
    jp,room=progstr.slot(tag[t],va)
    if b'%s' not in jp and b's' not in b''.join(m.group(4) for m in fmtlimit.CONV.finditer(jp)): continue
    need=fmtlimit.expand(jp,16)+1
    for s,sz in sites:
        flag='OVER' if sz is not None and need>sz else ('?' if sz is None else 'ok')
        print(flag,key,repr(jp.decode('cp932','replace')),s,sz,'need',need)
