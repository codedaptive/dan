# codechi:test zut
import pytest

from dan.hooks.zone_guard.glob_qualifier_commands import glob_qualifier_commands
from dan.hooks.zone_guard.unplaced_word import unplaced_word


@pytest.mark.parametrize("command,expected,by_name", [
    pytest.param("if(e:'git config --global x.y z':Z+f)", ["git config --global x.y z"], None,
                 id="keyword-unread-after-body"),
    pytest.param("then(e:'git config --global x.y z':$y)", None, False, id="keyword-expansion-after-body"),
    pytest.param("if(e:'git config --global x.y z':{a,b})", ["git config --global x.y z"], None,
                 id="keyword-brace-after-body"),
    pytest.param("if(e:'ls':$'\\x2bf')", None, False, id="keyword-ansi-after-body"),
    pytest.param("if(e:{'git config --global x.y z',x}:)", None, False, id="keyword-brace-in-body"),
    pytest.param("if(e:'ls':{.,/}+f)", None, False, id="keyword-brace-then-function"),
    pytest.param("if(e:$y)", None, False, id="keyword-unclosed-expansion"),
    pytest.param("then(e_ls$y)", None, False, id="keyword-word-unclosed-expansion"),
    pytest.param("if(f+r+f)", None, True, id="keyword-mode-function"),
    pytest.param('if(test -n "$x")', None, False, id="keyword-subshell-test"),
    pytest.param("if(^Y+f)", None, True, id="keyword-negated-short-circuit-function"),
    pytest.param("if(o$y)", None, False, id="keyword-sort-expansion"),
    pytest.param("if(o{+f,x})", None, False, id="keyword-sort-brace"),
    pytest.param("if(echo {c,b})", None, False, id="keyword-brace-closes-form"),
    pytest.param("if(es f{s,})", None, False, id="keyword-brace-closes-spaced-form"),
    pytest.param("if(cd $d)", None, False, id="keyword-subshell-spaced-expansion"),
    pytest.param("if(es $y)", None, False, id="keyword-spaced-letter-delimiter"),
    pytest.param('if(ea "$y")', None, False, id="keyword-spaced-quoted-letter-delimiter"),
    pytest.param("then(es $y)", None, False, id="then-spaced-letter-delimiter"),
    pytest.param('if test -n "$x"; then echo ok; fi', [], None, id="spaced-keyword"),
    pytest.param("if(+f)", None, True, id="keyword-function"),
    pytest.param("if(e:'git config --global x.y z':+f)", None, True, id="keyword-body-then-function"),
    pytest.param("echo { if(+f)", None, True, id="brace-keyword-function"),
    pytest.param("if(echo $(x))", None, False, id="keyword-subshell-substitution"),
    pytest.param("if(true)", [], None, id="keyword-subshell"),
    pytest.param("ls !(node_modules)", [], None, id="unclosed-attribute"),
    pytest.param("git for-each-ref --format=%(refname:short)", [], None, id="format-percent"),
    pytest.param("echo a(e_x$y)", None, False, id="unclosed-expansion"),
    pytest.param("echo *(o+f)", None, True, id="sort-function"),
    pytest.param("echo *(e:'ls':)", ["ls"], None, id="safe-exec"),
    pytest.param("git -C ~/r(N) zap", None, False, id="tilde-qualifier"),
    pytest.param('git -C "~/r"(N) zap', None, False, id="tilde-qualifier-double"),
    pytest.param('git -C "~"/r(N) zap', None, False, id="tilde-qualifier-partial"),
    pytest.param(r"git -C \~/r(N) zap", None, False, id="tilde-qualifier-escaped"),
    pytest.param("git -C '~/r'(N) zap", None, False, id="tilde-qualifier-single"),
    pytest.param('ls "r"(N)', [], None, id="quoted-non-tilde-qualifier"),
])
def test_glob_qualifier_commands(command, expected, by_name):
    if by_name is None:
        assert glob_qualifier_commands(command) == expected
    else:
        with pytest.raises(ValueError) as error:
            glob_qualifier_commands(command)
        assert getattr(error.value, "by_name", None) is by_name


@pytest.mark.parametrize("word,expected", [
    pytest.param("~/r(x", True, id="tilde-open-parenthesis"),
    pytest.param("~/r)", True, id="tilde-close-parenthesis"),
    pytest.param("~/r^x", True, id="tilde-caret"),
    pytest.param("~/r#", True, id="tilde-hash"),
    pytest.param("dir(1)", False, id="literal-parentheses"),
    pytest.param("a)b", False, id="literal-close-parenthesis"),
    pytest.param("a^b", False, id="literal-caret"),
    pytest.param("issue#3", False, id="literal-hash"),
    pytest.param("~/r", False, id="tilde-path"),
    pytest.param("~", False, id="tilde-home"),
])
def test_unplaced_word(word, expected):
    assert unplaced_word(word) is expected
