import re
from collections.abc import Iterator


_TOKEN = re.compile(
    r'(?P<skip>\s+|//[^\n]*)|(?P<block>/\*)'
    r'|(?P<raw>br|r)(?P<hashes>#*)"'
    r'|b?"(?:[^"\\]|\\.)*(?:"|\Z)'
    r"|b?'(?:[^'\\]|\\(?:x[\da-fA-F]{2}|u\{[\da-fA-F_]+\}|.))'"
    r'|\w+|.',
    re.DOTALL,
)
_COMMENT_EDGE = re.compile(r'/\*|\*/')
_CLOSING = {'(': ')', '[': ']', '{': '}'}


def _comment_end(text: str, start: int) -> int:
    depth = 1
    for edge in _COMMENT_EDGE.finditer(text, start):
        depth += 1 if edge[0] == '/*' else -1
        if not depth:
            return edge.end()
    return len(text)


def _tokens(text: str) -> Iterator[str]:
    pos = 0
    while token := _TOKEN.search(text, pos):
        pos = token.end()
        if token['block']:
            pos = _comment_end(text, pos)
        elif token['raw']:
            end = '"' + token['hashes']
            close = text.find(end, pos)
            if close < 0:
                return
            pos = close + len(end)
            yield '""'
        elif not token['skip']:
            yield token[0]


def _consume_group(tokens: Iterator[str], opener: str) -> bool:
    closing = [_CLOSING[opener]]
    previous = ''
    has_path = False
    for token in tokens:
        if token == closing[-1]:
            closing.pop()
            if not closing:
                return has_path
        elif token in _CLOSING:
            closing.append(_CLOSING[token])
        elif previous == 'path' and token == '=':
            has_path = True
        previous = token
    return False


def _item_heads(tokens: Iterator[str]) -> Iterator[list[str]]:
    head: list[str] = []
    for token in tokens:
        if token in {';', '{'}:
            yield [*head, token]
            head.clear()
            if token == '{':
                _consume_group(tokens, token)
        elif token == '[':
            has_path = _consume_group(tokens, token)
            if head == ['#', '!'] or (head == ['#'] and not has_path):
                head.clear()
            else:
                head.append(token)
        elif token == '(':
            _consume_group(tokens, token)
            head.append(token)
        else:
            head.append(token)


def cargo_declares_module(text: str, name: str, *, inline: bool = True) -> bool:
    endings = {';', '{'} if inline else {';'}
    for head in _item_heads(_tokens(text)):
        if head[-1] not in endings or head[-3:-1] != ['mod', name]:
            continue
        if head[:-3] in ([], ['pub'], ['pub', '(']):
            return True
    return False
