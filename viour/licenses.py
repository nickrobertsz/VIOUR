import re

def detect(text):
    norm = re.sub(r'\s+', ' ', text).lower()
    m = re.search(r'spdx-license-identifier:\s*(\S+)', norm)
    if m:
        x = m.group(1)
        for cand in ['MIT', 'BSD-2-Clause', 'BSD-3-Clause', 'Apache-2.0', 'GPL-3.0', 'GPL-2.0', 'LGPL', 'MPL-2.0', 'Unlicense', 'Zlib', 'CC-BY-NC', 'CC-BY']:
            if x.startswith(cand.lower()):
                return cand
    if 'gnu lesser general public license' in norm:
        return 'LGPL'
    if 'gnu general public license' in norm:
        if 'version 3' in norm:
            return 'GPL-3.0'
        if 'version 2' in norm:
            return 'GPL-2.0'
    if 'apache license' in norm:
        return 'Apache-2.0'
    if 'mozilla public license' in norm:
        return 'MPL-2.0'
    if 'permission is hereby granted, free of charge' in norm:
        return 'MIT'
    if 'redistribution and use in source and binary forms' in norm:
        if 'neither the name' in norm:
            return 'BSD-3-Clause'
        return 'BSD-2-Clause'
    if 'this is free and unencumbered software released into the public domain' in norm:
        return 'Unlicense'
    if "this software is provided 'as-is'" in norm:
        return 'Zlib'
    if 'attribution-noncommercial' in norm or 'cc by-nc' in norm:
        return 'CC-BY-NC'
    if 'creative commons attribution' in norm or 'cc by' in norm:
        return 'CC-BY'
    if 'all rights reserved' in norm or 'confidential' in norm:
        return 'proprietary'
    return 'unknown'

def use(name):
    if name in ('MIT', 'BSD-2-Clause', 'BSD-3-Clause', 'Apache-2.0', 'Zlib', 'Unlicense'):
        return 'copy with notice'
    if name in ('LGPL', 'MPL-2.0'):
        return 'link or keep separate'
    if name in ('GPL-3.0', 'GPL-2.0'):
        return 'separate program only'
    return 'ideas only'

