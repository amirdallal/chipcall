"""Split a shell command line into simple commands, the way the hooks need it.

Quoted text stays one word, so a commit message or a grep pattern that mentions a command is data, not a
command. Heredoc bodies and `#` comments are dropped for the same reason. `bash -c "..."` (also `-lc`,
`-ec` and other option clusters) and `eval ...` are opened up so the inner command is seen too. Leading
keywords (`if`, `do`, `!`), variable assignments and wrappers such as `env`, `sudo`, `timeout` or `xargs`
(with their options) are skipped to reach the real program.

`parse_scoped` also says which commands run in a child shell (inside `( )`, `$( )` or `bash -c`), where a
`cd` does not outlast the parentheses. With `powershell=True` a backslash is an ordinary character, as it
is in PowerShell, and a backtick stays in the word.
"""
import re
import shlex

SEP_CHARS = set("&|;()\n")
ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
KEYWORDS = {"if", "then", "else", "elif", "do", "while", "until", "!", "{", "}", "time", "fi", "done"}
WRAPPERS = {"env", "nice", "nohup", "sudo", "exec", "command", "xargs", "timeout", "stdbuf", "ionice", "wsl"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "fish"}
SHELL_VALUE_OPTS = {"-o", "+o", "-O", "+O", "--rcfile", "--init-file"}
HEREDOC = re.compile(r"(?<![<\d])<<-?(?!<)\s*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\1")  # not `<<<` or `1<<n`


def drop_heredocs(cmd):
    """Remove the body lines of every heredoc; they are data fed to a program, not commands."""
    out, end = [], None
    for line in cmd.replace("\r", "").split("\n"):
        if end is not None:
            if line.strip() == end:
                end = None
            continue
        out.append(line)
        m = HEREDOC.search(line)
        if m:
            end = m.group(2)
    return "\n".join(out)


def _unquoted(cmd, escape):
    """Yield (index, char) for every character outside quotes, skipping escaped ones."""
    quote, i = None, 0
    while i < len(cmd):
        c = cmd[i]
        if quote:
            if c == escape and quote == '"':
                i += 1
            elif c == quote:
                quote = None
        elif c == escape:
            yield i, c
            i += 1
        elif c in "'\"":
            quote = c
        else:
            yield i, c
        i += 1


def drop_comments(cmd, escape="\\"):
    """Cut every `#` comment: an unquoted `#` at the start of a word runs to the end of its line. A
    comment that holds a quote, a backtick or a parenthesis is kept as words: the quote scan here is
    simple, and such a `#` may sit inside a nested `"$( )"` rather than start a comment."""
    cuts, skip_to = [], -1
    for i, c in _unquoted(cmd, escape):
        if i < skip_to or c != "#" or (i and cmd[i - 1] not in " \t\n;&|()"):
            continue
        if i > 1 and cmd[i - 1] in " \t" and cmd[i - 2] == escape:
            continue  # `fix\ #12`: the space is escaped, so `#` is inside a word
        end = cmd.find("\n", i)
        end = len(cmd) if end < 0 else end
        if re.search(r"['\"`()]", cmd[i:end]):
            continue
        skip_to = end
        cuts.append((i, end))
    for start, end in reversed(cuts):
        cmd = cmd[:start] + cmd[end:]
    return cmd


def drop_redirects(cmd, escape="\\"):
    """Remove redirections (`2>&1`, `>/dev/null`, `2>$null`, `<<<word`) with their targets, so a file
    name or an fd number is not read as a branch. `<(` and `>(` become a plain `(`, a child shell."""
    marks = {i for i, c in _unquoted(cmd, escape) if c in "<>"}
    out, i = [], 0
    while i < len(cmd):
        if i not in marks:
            out.append(cmd[i])
            i += 1
            continue
        if cmd[i + 1:i + 2] == "(":
            out.append(" ")
            i += 1
            continue
        k = len(out)
        while k and out[k - 1].isdigit():
            k -= 1
        if k != len(out) and k and out[k - 1] not in " \t\n;&|(":
            k = len(out)  # `foo2>x`: the digits belong to the word before
        if k and out[k - 1] == "&" and (k == 1 or out[k - 2] in " \t\n"):
            k -= 1  # `&>file`
        del out[k:]
        while i < len(cmd) and cmd[i] in "<>&|":
            i += 1
        while i < len(cmd) and cmd[i] in " \t":
            i += 1
        quote = None
        while i < len(cmd):
            c = cmd[i]
            if quote:
                quote = None if c == quote else quote
            elif c in "'\"":
                quote = c
            elif c in " \t\n;&|()<>":
                break
            i += 1
        out.append(" ")
    return "".join(out)


def bare_backslash(cmd):
    """True when an unquoted backslash sits before a letter or digit, as in a Windows path. A POSIX shell
    drops that backslash (`C:\\work` becomes `C:work`), so the path cannot be read safely."""
    return any(c == "\\" and re.match(r"[A-Za-z0-9]", cmd[i + 1:i + 2]) for i, c in _unquoted(cmd, None))


def _raw_segments(cmd, powershell=False):
    """([(words, scoped)], complete). complete is False when an unclosed quote cut the parse short."""
    escape = "`" if powershell else "\\"
    text = drop_heredocs(cmd).replace(escape + "\n", " ")  # a line continuation joins the two lines
    text = drop_redirects(drop_comments(text, escape), escape)
    # A newline ends a command like `;` does. Inside quotes the `;` is only text, so nothing changes there.
    lex = shlex.shlex(text.replace("\n", " ; "), posix=True, punctuation_chars=True)
    lex.whitespace = " \t"
    lex.whitespace_split = True
    lex.commenters = ""  # comments are already gone; shlex would also cut `a#b` mid-word
    if powershell:
        lex.escape = ""  # a backslash is part of a path; a backtick stays in the word and makes it unsure
    out, cur, depth, scoped, complete = [], [], 0, False, True
    try:
        for tok in lex:
            if tok and set(tok) <= SEP_CHARS:
                if cur:
                    out.append((cur, scoped))
                cur = []
                depth = max(0, depth + tok.count("(") - tok.count(")"))
            else:
                if not cur:
                    scoped = depth > 0
                cur.append(tok)
    except ValueError:
        complete = False
    if cur:
        out.append((cur, scoped))
    return out, complete


def program(word):
    """`/usr/bin/git.exe` -> `git`."""
    name = re.split(r"[\\/]", word)[-1].lower()
    for ext in (".exe", ".cmd", ".bat"):
        if name.endswith(ext):
            name = name[: -len(ext)]
    return name


def strip_prefix(words):
    """Skip keywords, VAR=value words, and wrappers with their options and option values."""
    i = 0
    while i < len(words):
        w = words[i]
        if w in KEYWORDS or ASSIGN.match(w):
            i += 1
        elif program(w) in WRAPPERS:
            i += 1
            while i < len(words) and (words[i].startswith("-") or ASSIGN.match(words[i])
                                      or re.fullmatch(r"[\d.]+[smhd]?", words[i])):
                takes_value = re.fullmatch(r"-[A-Za-z]", words[i]) and i + 1 < len(words)
                i += 2 if takes_value and not words[i + 1].startswith("-") and \
                    program(words[i + 1]) not in ("git", "gh") else 1
        else:
            break
    return words[i:]


def shell_command_string(words):
    """The command string of `bash [options] -c STRING`, with `-c` alone or in a cluster such as `-lc`;
    None when the shell is not given one."""
    has_c, i = False, 1
    while i < len(words):
        w = words[i]
        if w in SHELL_VALUE_OPTS:
            i += 2
            continue
        if w == "--":
            i += 1
            break
        if not re.match(r"[-+]", w):
            break
        if re.fullmatch(r"-[A-Za-z]+", w) and "c" in w:
            has_c = True
        i += 1
    return words[i] if has_c and i < len(words) else None


def parse_scoped(cmd, depth=0, powershell=False):
    """([(words, scoped)], complete): each command is its words, starting with its program, and whether
    it runs in a child shell."""
    out = []
    raw, complete = _raw_segments(cmd or "", powershell)
    for words, scoped in raw:
        words = strip_prefix(words)
        if not words:
            continue
        inner = shell_command_string(words) if program(words[0]) in SHELLS else None
        if (inner is not None or program(words[0]) == "eval") and depth >= 2:
            complete = False  # nested deeper than the parser opens: the caller treats it as unreadable
            continue
        if inner is not None:
            sub, ok = parse_scoped(inner, depth + 1)
            out += [(w, True) for w, _s in sub]
            complete = complete and ok
            continue
        if program(words[0]) == "eval" and len(words) > 1:
            sub, ok = parse_scoped(" ".join(words[1:]), depth + 1)
            out += [(w, scoped or s) for w, s in sub]
            complete = complete and ok
            continue
        out.append((words, scoped))
    return out, complete


def parse(cmd, depth=0):
    """(simple commands, complete): each command is a list of words starting with its program."""
    items, complete = parse_scoped(cmd, depth)
    return [w for w, _s in items], complete


def segments(cmd):
    return parse(cmd)[0]
