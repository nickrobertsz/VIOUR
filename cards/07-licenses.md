---
target: viour/licenses.py
lang: python
test: tests/cards/test_licenses.py
---
Recognises licences of reference material from their text.
`detect(text)`: returns one of 'MIT', 'BSD-2-Clause', 'BSD-3-Clause', 'Apache-2.0', 'GPL-3.0', 'GPL-2.0', 'LGPL', 'MPL-2.0', 'Unlicense', 'Zlib', 'CC-BY', 'CC-BY-NC', 'proprietary', 'unknown'. Compare without regard to case and with every run of white space treated as one space. Check in this order, the first match wins:
1. an SPDX line `SPDX-License-Identifier: X`: X starts with 'MIT', 'BSD-2-Clause', 'BSD-3-Clause', 'Apache-2.0', 'GPL-3.0', 'GPL-2.0', 'LGPL', 'MPL-2.0', 'Unlicense', 'Zlib', 'CC-BY-NC', 'CC-BY' (try them in this order)
2. 'gnu lesser general public license' -> LGPL; 'gnu general public license' with 'version 3' -> GPL-3.0, with 'version 2' -> GPL-2.0
3. 'apache license' -> Apache-2.0; 'mozilla public license' -> MPL-2.0
4. 'permission is hereby granted, free of charge' -> MIT
5. 'redistribution and use in source and binary forms' -> BSD-3-Clause when 'neither the name' is also there, else BSD-2-Clause
6. 'this is free and unencumbered software released into the public domain' -> Unlicense; "this software is provided 'as-is'" -> Zlib
7. 'attribution-noncommercial' or 'cc by-nc' -> CC-BY-NC; 'creative commons attribution' or 'cc by' -> CC-BY
8. 'all rights reserved' or 'confidential' -> proprietary
`use(name)`: 'copy with notice' for MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, Zlib, Unlicense; 'link or keep separate' for LGPL, MPL-2.0; 'separate program only' for GPL-3.0, GPL-2.0; 'ideas only' for everything else.
