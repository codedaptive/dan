# codechi:test zut
import pytest

from dan.hooks.zone_guard.shows_write import shows_write


@pytest.mark.parametrize("cmd,text,expected", [
    pytest.param("python", "open('x','w')", True, id="python-open-write"),
    pytest.param("python", "open('x', mode='a')", True, id="python-open-append"),
    pytest.param("python", "Path('x').write_text('1')", True, id="python-write-text"),
    pytest.param("python", "os.replace('a','b')", True, id="python-os-replace"),
    pytest.param("python", "os.open('x', os.O_WRONLY)", True, id="python-os-open"),
    pytest.param("python", "shutil.copy('a','b')", True, id="python-shutil-copy"),
    pytest.param("python", "Path('x').unlink()", True, id="python-unlink"),
    pytest.param("python", "subprocess.run(['cp','a','b'])", True, id="python-subprocess-cp"),
    pytest.param("python", "os.system('rm x')", True, id="python-system-rm"),
    pytest.param("python", "print(open('x').read())", False, id="python-open-read-default"),
    pytest.param("python", "open('x','r')", False, id="python-open-read"),
    pytest.param("python", "json.load(open('x'))", False, id="python-json-load"),
    pytest.param("python", "d.copy()", False, id="python-dict-copy"),
    pytest.param("python", "shutil.which('x')", False, id="python-shutil-which"),
    pytest.param("python", "'a'.replace('b','c')", False, id="python-string-replace"),
    pytest.param("python", "Path('a').replace('b')", False, id="python-path-replace-limit"),
    pytest.param("node", "fs.writeFileSync('x','1')", True, id="node-write"),
    pytest.param("node", "fs.rmSync('x')", True, id="node-rm"),
    pytest.param("node", "fs.readFileSync('x')", False, id="node-read"),
    pytest.param("perl", 'open(F, ">", "x")', True, id="perl-open-write"),
    pytest.param("perl", 'unlink("x")', True, id="perl-unlink"),
    pytest.param("perl", '`rm x`', True, id="perl-backtick"),
    pytest.param("perl", "open(F, '<', 'x')", False, id="perl-open-read"),
    pytest.param("perl", "print 1", False, id="perl-print"),
    pytest.param("awk", 'print $1 > "f"', True, id="awk-redirect"),
    pytest.param("awk", 'system("cp a b")', True, id="awk-system"),
    pytest.param("awk", "print $1", False, id="awk-print"),
    pytest.param("ruby", 'File.write("x","1")', True, id="ruby-file-write"),
    pytest.param("ruby", 'File.open("x","w")', True, id="ruby-open-write"),
    pytest.param("ruby", 'IO.write("x","1")', True, id="ruby-io-write"),
    pytest.param("ruby", 'IO.binwrite("x","1")', True, id="ruby-io-binwrite"),
    pytest.param("ruby", 'IO.copy_stream("a","b")', True, id="ruby-io-copy-stream"),
    pytest.param("ruby", 'File.new("x","w")', True, id="ruby-file-new-write"),
    pytest.param("ruby", 'File.open "x", "w"', True, id="ruby-open-write-no-parens"),
    pytest.param("ruby", 'open "x", "w"', True, id="ruby-bare-open-write-no-parens"),
    pytest.param("ruby", 'File.new("x")', False, id="ruby-file-new-default"),
    pytest.param("ruby", 'FileUtils.rm("x")', True, id="ruby-fileutils-rm"),
    pytest.param("ruby", 'File.delete("x")', True, id="ruby-delete"),
    pytest.param("ruby", 'system("cp a b")', True, id="ruby-system"),
    pytest.param("ruby", 'puts File.read("x")', False, id="ruby-read"),
    pytest.param("ruby", 'File.open("x")', False, id="ruby-open-default"),
    pytest.param("ruby", "puts 1", False, id="ruby-puts"),
])
def test_shows_write(cmd, text, expected):
    assert shows_write(cmd, text) is expected
