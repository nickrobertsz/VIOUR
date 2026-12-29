"""What generated source may contain. Checked before anything is compiled; the sandbox is the second wall, not the first."""
import re
CPP = [(r'\b(system|popen|fork|vfork|execv?[pel]*|posix_spawnp?)\s*\(', 'starting programs'), (r'#\s*include\s*<(sys/socket|netinet/|arpa/|netdb|sys/ptrace|sys/mount|sys/reboot|dlfcn|spawn)', 'network or system interfaces'), (r'\b(ptrace|mount|umount2?|reboot|kill|setuid|chmod|chown|unlink|rmdir|remove|rename)\s*\(', 'system calls on files or processes'), (r'std::filesystem::(remove|rename|resize|create|copy|permissions)', 'changing files')]
PY = [(r'\b(subprocess|socket|ctypes|shutil|pty|urllib|requests|http\.client|multiprocessing)\b', 'module that is not allowed here'), (r'\bos\.(system|popen|exec\w*|spawn\w*|fork|kill|remove|unlink|rmdir|rename|chmod|chown|environ)', 'system access'), (r'(?<![.\w])(eval|exec|compile|__import__)\s*\(', 'running text as code')]
JS = [(r'\b(eval|Function|require|fetch|XMLHttpRequest|WebSocket|importScripts)\s*\(', 'network, modules or running text as code'), (r'\bimport\b', 'import'), (r'\b(process|localStorage|globalThis)\b', 'access outside the task')]
def violations(text, lang, allow=()):
    text = re.sub(r'//[^\n]*|/\*.*?\*/', '', text, flags=re.S) if lang in ('cpp', 'glsl', 'js') else re.sub(r'#[^\n]*', '', text)
    return [f'{why}: {m.group(0).strip()}' for rx, why in {'python': PY, 'js': JS}.get(lang, CPP) for m in [re.search(rx, text)] if m and not any(a in m.group(0) for a in allow)]
