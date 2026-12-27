# codechi:test zut
import pytest

from dan.hooks.zone_guard.sed_perl_inplace_files import sed_perl_inplace_files


@pytest.mark.parametrize("cmd,args,expected", [
    pytest.param("sed", ["-i.b k", "s/a/b/", "/w/f"], ["/w/f"], id="sed-space"),
    pytest.param("sed", ["-i.b\nk", "s/a/b/", "/w/f"], ["/w/f"], id="sed-newline"),
    pytest.param("sed", ["-i.b\tk", "s/a/b/", "/w/f"], ["/w/f"], id="sed-tab"),
    pytest.param("perl", ["-i.b k", "-pe", "1", "/w/f"], ["/w/f"], id="perl-space"),
    pytest.param("perl", ["-i.b\nk", "-pe", "1", "/w/f"], ["/w/f"], id="perl-newline"),
    pytest.param("sed", ["-i", "s/a/b/", "/w/f"], ["/w/f"], id="sed-inplace"),
    pytest.param("sed", ["-i.bak", "s/a/b/", "/w/f"], ["/w/f"], id="sed-backup"),
    pytest.param("perl", ["-i", "-pe", "1", "/w/f"], ["/w/f"], id="perl-inplace"),
    pytest.param("perl", ["-pe", "1", "-i.save", "/w/f"], ["/w/f"], id="perl-suffix-ending-e-after-script"),
    pytest.param("perl", ["-i.bake", "-pe", "1", "/w/f"], ["/w/f"], id="perl-suffix-ending-e-first"),
    pytest.param("perl", ["-pie", "prog.pl", "/w/f"], ["/w/f"], id="perl-cluster-i-then-e-suffix"),
    pytest.param("perl", ["-I/tmp/stage", "-i", "-pe", "1", "/w/f"], ["/w/f"], id="perl-include-dir-ending-e"),
    pytest.param("perl", ["-Mcache", "-i", "-pe", "1", "/w/f"], ["/w/f"], id="perl-module-ending-e"),
    pytest.param("sed", ["--in-place=.b k", "s/a/b/", "/w/f"], ["/w/f"], id="sed-long-inplace"),
    pytest.param("sed", ["--in", "s/a/b/", "/w/f"], ["/w/f"], id="sed-inplace-prefix-in"),
    pytest.param("sed", ["--in-pl", "s/a/b/", "/w/f"], ["/w/f"], id="sed-inplace-prefix-in-pl"),
    pytest.param("sed", ["-i", "-e", "s/a/b/", "--", "-file"], ["-file"], id="sed-end-options-explicit-script"),
    pytest.param("sed", ["-i", "s/a/b/", "--", "-file"], ["-file"], id="sed-end-options-implicit-script"),
    pytest.param("sed", ["--quiet", "p", "/w/f"], [], id="sed-quiet-read"),
    pytest.param("sed", ["-n", "p", "/w/f"], [], id="sed-n-read"),
])
def test_sed_perl_inplace_files(cmd, args, expected):
    assert sed_perl_inplace_files(cmd, args) == expected
