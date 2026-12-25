"""What each character of a JavaScript file is, for the merge gate. The file is only read as text; nothing in it is run.

read(text) -> (classes, "") or (None, "why, line N"). One letter per character: c code, s quoted text, t template text, r regular expression,
l line comment, b block comment. It is not a parser. Wherever it cannot be sure, it gives up on the whole file, and the gate then judges the raw lines."""
import re
import unicodedata

ENDS = "\n\r\u2028\u2029"  # where JavaScript ends a line
SPACE = " \t" + ENDS
CONTROL = ("if", "while", "for", "with", "await")  # a "/" after the ")" of one of these may start a regular expression (await: for await (...))
BEFORE_REGEX = frozenset("return typeof case in delete void throw new else do instanceof".split())
# after these words a "/" may be either, or their meaning depends on the place
UNSURE_WORDS = frozenset("await yield of async let static get set if for while with switch catch function var const class extends import export from as break continue debugger default "
                         "finally try enum implements interface package private protected public target meta".split())
NAME = re.compile(r"[A-Za-z_$#][A-Za-z0-9_$]*")
NUMBER = re.compile(r"\.?[0-9][A-Za-z0-9_.]*")
PUNCTUATION = frozenset("{}()[];,<>+-*/%&|^!~?:=.")


class Unsure(Exception):
    pass


def quoted(text, i):
    """The index after the string that opens at i."""
    q, i = text[i], i + 1
    while i < len(text):
        if text[i] == "\\":
            i += 3 if text[i + 1:i + 3] == "\r\n" else 2  # a continued line
        elif text[i] == q:
            return i + 1
        elif text[i] in "\n\r":
            break
        else:
            i += 1
    raise Unsure("a string does not end", i)


def template(text, i):
    """From i inside a template: (the index after its closing backtick, False), or (the index of the next "${", True)."""
    while i < len(text):
        if text[i] == "\\":
            i += 2
        elif text[i] == "`":
            return i + 1, False
        elif text.startswith("${", i):
            return i, True
        else:
            i += 1
    raise Unsure("a template does not end", len(text))


def regex(text, i):
    """The index after the regular expression that opens at i."""
    i, inside = i + 1, False
    while i < len(text) and text[i] not in ENDS:
        c = text[i]
        if c == "\\":
            if text[i + 1:i + 2] in ("", *ENDS):
                break
            i += 1
        elif inside:
            inside = c != "]"
        elif c == "[":
            inside = True
        elif c == "/":
            flags = NAME.match(text, i + 1) or NUMBER.match(text, i + 1)
            if flags and set(flags[0]) - set("dgimsuvy"):
                raise Unsure("a regular expression has an unknown flag", i)
            return flags.end() if flags else i + 1
        i += 1
    raise Unsure("a regular expression does not end", i)


def scan(text, out):
    def mark(a, b, k):
        out[a:b] = k * (b - a)

    def templated(a, j):
        """Template text from a, searched from j."""
        end, opens = template(text, j)
        mark(a, end, "t")
        if opens:
            stack.append(("${", None))
            return end + 2, "regex", None
        return end, "divide", None

    for k, c in enumerate(text):
        if c not in "\t\n\r" and unicodedata.category(c) in ("Cc", "Cf", "Cs", "Co", "Cn"):
            raise Unsure("a control or direction character", k)
    for mark_ in ("<!--", "-->"):
        if mark_ in text:
            raise Unsure("an HTML-like comment", text.index(mark_))
    # after: what a "/" would be next ("divide", "regex" or "unsure"); word: the last token if it was a name that is no property
    # broke: a line has ended since the last token, so a semicolon may have been put there and a "/" may open a regular expression after all
    stack, after, word, prop, broke, i, n = [], "regex", None, False, False, 0, len(text)
    while i < n:
        c, two = text[i], text[i:i + 2]
        if c in SPACE:
            broke = broke or c in ENDS
            i += 1
            continue
        if two == "//":
            if text[i + 2:i + 3] in ("#", "@"):
                raise Unsure("a tool comment", i)
            j = next((j for j in range(i + 2, n) if text[j] in ENDS), n)
            mark(i, j, "l")
            i = j
            continue
        if two == "/*":
            end = text.find("*/", i + 2)
            if end < 0 or text[i + 2:i + 3] == "#":
                raise Unsure("a block comment does not end, or is a tool comment", i)
            mark(i, end + 2, "b")
            broke = broke or any(x in ENDS for x in text[i:end])
            i = end + 2
            continue
        ended, broke = broke, False
        if c in "\"'":
            j = quoted(text, i)
            mark(i, j, "s")
            i, after, word, prop = j, "divide", None, False
        elif c == "`":
            i, after, word = templated(i, i + 1)
            prop = False
        elif c == "/" and after == "regex":
            j = regex(text, i)
            mark(i, j, "r")
            i, after, word, prop = j, "divide", None, False
        elif c == "/" and (after == "unsure" or ended):
            raise Unsure("a / that may divide or start a regular expression", i)
        elif NUMBER.match(text, i):
            i, after, word, prop = NUMBER.match(text, i).end(), "divide", None, False
        elif NAME.match(text, i):
            if two == "#!":
                raise Unsure("#!", i)
            name = NAME.match(text, i)[0]
            i += len(name)
            if prop:
                after, word = "divide", None
            else:
                after, word = "regex" if name in BEFORE_REGEX else "unsure" if name in UNSURE_WORDS else "divide", name
            prop = False
        elif c not in PUNCTUATION:
            raise Unsure("a sign the reader does not know: %r" % c, i)
        else:
            if text.startswith("...", i):
                tok = "..."
            elif two in ("++", "--") or two == "?." and not text[i + 2:i + 3].isdigit():
                tok = two
            else:
                tok = c
            prop = tok in (".", "?.")
            if tok in ("(", "[", "{"):
                stack.append((tok, word))
                after = "regex"
            elif tok in (")", "]", "}"):
                top, before = stack.pop() if stack else (None, None)
                if tok == "}" and top == "${":
                    i, after, word = templated(i + 1, i + 1)
                    continue
                if top != {")": "(", "]": "[", "}": "{"}[tok]:
                    raise Unsure("brackets do not fit", i)
                after = "unsure" if tok == "}" or tok == ")" and before in CONTROL else "divide"
            else:
                after = "unsure" if tok in (".", "?.", "++", "--") else "regex"
            word = None
            i += len(tok)
    if stack:
        raise Unsure("a bracket or template is left open", n)


def read(text):
    out = ["c"] * len(text)
    try:
        scan(text, out)
    except Unsure as e:
        why, at = e.args
        return None, "%s, line %d" % (why, text.count("\n", 0, at) + 1)
    return "".join(out), ""
