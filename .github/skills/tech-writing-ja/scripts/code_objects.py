"""List test objects that a document's code blocks create, change, use and remove (read-only).

Usage: python -I code_objects.py FILE [--from "4."] [--to "まとめ"]

--from / --to take the start of a ## heading (for example "4." for the hands-on part).
Without them the whole document is read.

For every fenced code block it finds common create / change / remove / use commands
(PowerShell New-/Set-/Remove-/Get- cmdlets, Windows tools such as setspn, reg, auditpol,
and Unix / cloud CLIs such as mkdir/rm, useradd/userdel, kubectl, docker, az, aws, gcloud)
and the names they act on, then prints, per name, the sections in reading order with flags:
  USED-BEFORE-CREATE, USED-AFTER-REMOVE, NOT-REMOVED, CREATED-TWICE, NO-CREATE
This is a heuristic. Names built from variables are shown as they appear, and a command
that is not in the rules is not seen. A reviewer must confirm each flag in the document.
"""
import os
import re
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from doclib import FENCE_RE, arg_value, head_num, parse, positional  # noqa: E402

N = r"""['"]?([^'"\s`;|)]+)"""
RULES = [
    ("create", re.compile(r"\bNew-AD\w+\b.*?-Name\s+" + N, re.I)),
    ("create", re.compile(r"\bNew-(?!Object\b|Guid\b|TimeSpan\b|PSDrive\b|Variable\b|ItemProperty\b)\w+\b.*?-(?:Name|Path)\s+" + N, re.I)),
    ("change", re.compile(r"\bSet-(?!Location\b|Variable\b|StrictMode\b)\w+\b\s+(?:-Identity\s+|-Name\s+|-Path\s+)?" + N, re.I)),
    ("change", re.compile(r"\bAdd-ADGroupMember\b\s+(?:-Identity\s+)?" + N, re.I)),
    ("change", re.compile(r"\bsetspn(?:\.exe)?\s+-[sSaA]\s+(\S+)\s+(\S+)", re.I)),
    ("change", re.compile(r"\bauditpol(?:\.exe)?\s+/set\b.*?/subcategory:\"?([^\"/]+)", re.I)),
    ("change", re.compile(r"\breg(?:\.exe)?\s+add\s+(\S+)", re.I)),
    ("remove", re.compile(r"\bRemove-(?!Variable\b)\w+\b\s+(?:-Identity\s+|-Name\s+|-Path\s+|-LiteralPath\s+)?" + N, re.I)),
    ("remove", re.compile(r"\bsetspn(?:\.exe)?\s+-[dD]\s+(\S+)\s+(\S+)", re.I)),
    ("remove", re.compile(r"\breg(?:\.exe)?\s+delete\s+(\S+)", re.I)),
    ("create", re.compile(r"\b(?:mkdir|touch)\s+(?:-p\s+)?(\S+)")),
    ("remove", re.compile(r"\b(?:rm|rmdir)\s+(?:-[rf]+\s+)*(\S+)")),
    ("create", re.compile(r"\b(?:useradd|adduser|groupadd)\s+(?:-\S+\s+)*(\S+)")),
    ("remove", re.compile(r"\b(?:userdel|deluser|groupdel)\s+(?:-\S+\s+)*(\S+)")),
    ("create", re.compile(r"\bkubectl\s+create\s+\S+\s+(\S+)")),
    ("remove", re.compile(r"\bkubectl\s+delete\s+\S+\s+(\S+)")),
    ("create", re.compile(r"\bdocker\s+(?:run|create)\b.*?--name[= ](\S+)")),
    ("remove", re.compile(r"\bdocker\s+rm\s+(?:-f\s+)?(\S+)")),
    ("create", re.compile(r"\b(?:az|gcloud|aws)\s+[\w -]*?\bcreate\b.*?(?:--name|-n)[= ](\S+)")),
    ("remove", re.compile(r"\b(?:az|gcloud|aws)\s+[\w -]*?\bdelete\b.*?(?:--name|-n)[= ](\S+)")),
]
USE = re.compile(r"\b(?:Get-\w+|Test-Path|klist(?:\.exe)?\s+get|cat|ls|kubectl\s+get\s+\S+|docker\s+(?:exec|logs|inspect))\s+(?:-Identity\s+|-Name\s+|-Path\s+|-Filter\s+)?" + N, re.I)


def main():
    argv = sys.argv[1:]
    pos = positional(argv, {"--from", "--to"})
    if not pos:
        sys.exit(__doc__)
    path = os.path.abspath(pos[0])
    lines, _, headings = parse(path)
    frm, to = arg_value(argv, "--from"), arg_value(argv, "--to")
    start, end = 1, len(lines) + 1
    if frm:
        start = next((ln for lvl, t, ln in headings if lvl == 2 and t.startswith(frm)), None)
        if not start:
            sys.exit(f"no ## heading starting with {frm!r}")
        end = next((ln for lvl, t, ln in headings if lvl == 2 and ln > start), len(lines) + 1)
    if to:
        end = next((ln for lvl, t, ln in headings if lvl == 2 and ln > start and t.startswith(to)), end)
    secs = [(ln, head_num(t)[0] or t[:20]) for lvl, t, ln in headings if start <= ln < end and lvl >= 2]

    def sec(i):
        cur = None
        for ln, n in secs:
            if ln <= i:
                cur = n
        return cur

    events, fence = {}, None
    for i in range(start, end):
        ln = lines[i - 1]
        m = FENCE_RE.match(ln)
        if m:
            fence = None if fence else m.group(1)[0]
            continue
        if not fence or ln.lstrip().startswith(("#", "//", "REM ")):
            continue
        seen = set()
        for kind, rx in RULES:
            for mm in rx.finditer(ln):
                name = mm.group(mm.lastindex).strip(",;\"'")
                if name.startswith("-") or not re.search(r"[\w$]", name) or (name, kind) in seen:
                    continue
                seen.add((name, kind))
                events.setdefault(name, []).append((i, sec(i), kind))
        for mm in USE.finditer(ln):
            nm = mm.group(1).strip(",;\"'")
            if nm in events:
                events[nm].append((i, sec(i), "use"))
    print(f"{os.path.basename(path)}: lines {start}-{end - 1}, {len(events)} names")
    for name, ev in sorted(events.items(), key=lambda kv: kv[1][0][0]):
        kinds = [k for _, _, k in ev]
        flags = []
        if "create" not in kinds and ("change" in kinds or "use" in kinds):
            flags.append("NO-CREATE")
        if "create" in kinds and "remove" not in kinds:
            flags.append("NOT-REMOVED")
        if kinds.count("create") > 1:
            flags.append("CREATED-TWICE")
        last_rm = max((i for i, _, k in ev if k == "remove"), default=None)
        if last_rm and any(i > last_rm and k in ("use", "change") for i, _, k in ev):
            if not any(i > last_rm and k == "create" for i, _, k in ev):
                flags.append("USED-AFTER-REMOVE")
        first_create = min((i for i, _, k in ev if k == "create"), default=None)
        if first_create and any(i < first_create and k in ("use", "change") for i, _, k in ev):
            flags.append("USED-BEFORE-CREATE")
        seq = " → ".join(f"{k}@{s}(L{i})" for i, s, k in ev)
        print(f"- {name}  {' '.join(flags)}\n    {seq}")


main()
