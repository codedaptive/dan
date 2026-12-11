# missing_file_refs: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def missing_file_refs(lines, tracked, names, removed=()):
    """File names on these added Markdown lines that name no tracked file. A name also on one of the removed lines was
    there before the landing, so it is not one the landing added (spec v5.1: file references added to Markdown are
    checked; moot #4205, 2026-11-13: rewording a commit id on an old changelog line re-raised a file that moved after
    the entry was written). A line with EXTERNAL_MARK is skipped: it cites another repository's files or a package's
    own file list (moot #3901, 2026-11-12: FactExtractionKit's SPEC named ai-model-lab files and a finder package's
    contents, and each NOTE cost a lane turn)."""
    had = {ref for line in removed for ref in FILE_REF.findall(line)}
    broken = []
    for line in lines:
        if EXTERNAL_MARK in line.lower():
            continue
        for ref in FILE_REF.findall(line):
            if ref in had or ref in tracked or (("/" not in ref) and ref in names) \
                    or any(t_.endswith("/" + ref) for t_ in tracked):
                continue
            broken.append(ref)
    return broken


FILE_REF = re.compile(r"(?<![\w/.+-])((?:[\w.+-]+/)*[\w.+-]+\.(?:swift|rs|py|ts|js|md|toml|json|ya?ml|sh|c|h|m|mm|sql))(?![\w-])(?::\d+(?:-\d+)?)?")
# A plus sign is part of a name: Type+Extension.swift is the house name for an extension file (Orc-Moot #4292, D469).
# (?![\w-]) after the extension: `AuditGate.contentID` is not a file AuditGate.c, nor `Substrate.mutate` Substrate.m,
# nor `[package.metadata.moot-test]` package.metadata.m (moot #12584: every zone documenting Swift API was told so).
