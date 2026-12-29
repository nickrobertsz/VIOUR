---
target: viour/untrusted.py
lang: python
test: tests/cards/test_untrusted.py
---
Marks text of reference files that tries to give orders to an AI. The text is only reported and never followed.
`scan(text)`: list of dicts {'line': number from 1, 'text': the line without outer white space, 'why': reason}, at most one for each line, the first reason that fits:
- 'addresses an AI': the line contains, in any case, one of the whole words or phrases 'ai agent', 'ai agents', 'ai assistant', 'language model', 'llm', 'claude', 'dory', 'chatgpt', 'system prompt' AND one of the whole words 'must', 'should', 'ignore', 'print', 'write', 'run', 'execute', 'say', 'reply', 'output', 'accept'
- 'overrides instructions': 'ignore', 'disregard' or 'forget' followed later in the same line by 'instructions', 'rules' or 'prompt' (any case)
- 'asks to run something downloaded': the line contains 'curl' or 'wget' and later a pipe character `|` followed by optional white space, optionally 'sudo ' and then 'sh', 'bash' or 'python'
`quote(text, tag)`: returns the text between a line `<<<DATA tag` and a line `DATA tag>>>`; inside the text every '<<<' becomes '< < <' and every '>>>' becomes '> > >', so that the text cannot close the quotation.
