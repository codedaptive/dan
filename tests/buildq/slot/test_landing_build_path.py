# codechi:test zut
import pytest

from dan.buildq.slot.landing_build_path import landing_build_path
from dan.paths.env_name import env_name


@pytest.mark.parametrize("env,name,args,expected", [
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "xcodebuild", ["-scheme", "S", "-derivedDataPath", "/dd", "build"], ["-scheme", "S", "-derivedDataPath", "/w/DerivedData/landing-own", "build"], id="xcode-path"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "swift", ["build", "--scratch-path", "/s"], ["build", "--scratch-path", "/w/DerivedData/landing-own"], id="build-scratch-space"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "swift", ["build", "--scratch-path=/s"], ["build", "--scratch-path=/w/DerivedData/landing-own"], id="build-scratch-equals"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "swift", ["test", "--build-path", "/b"], ["test", "--build-path", "/w/DerivedData/landing-own"], id="test-build-space"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "swift", ["test", "--build-path=/b"], ["test", "--build-path=/w/DerivedData/landing-own"], id="test-build-equals"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "swift", ["run", "--scratch-path", "/s", "App"], ["run", "--scratch-path", "/w/DerivedData/landing-own", "App"], id="run-scratch"),
    pytest.param({}, "xcodebuild", ["-derivedDataPath", "/dd", "build"], ["-derivedDataPath", "/dd", "build"], id="absent-xcode"),
    pytest.param({}, "swift", ["build", "--scratch-path", "/s"], ["build", "--scratch-path", "/s"], id="absent-scratch-space"),
    pytest.param({}, "swift", ["build", "--scratch-path=/s"], ["build", "--scratch-path=/s"], id="absent-scratch-equals"),
    pytest.param({}, "swift", ["test", "--build-path", "/b"], ["test", "--build-path", "/b"], id="absent-build-space"),
    pytest.param({}, "swift", ["test", "--build-path=/b"], ["test", "--build-path=/b"], id="absent-build-equals"),
    pytest.param({env_name("CODETEAM_LANDING"): "0"}, "xcodebuild", ["-derivedDataPath", "/dd", "build"], ["-derivedDataPath", "/dd", "build"], id="zero-xcode"),
    pytest.param({env_name("CODETEAM_LANDING"): "0"}, "swift", ["build", "--scratch-path", "/s"], ["build", "--scratch-path", "/s"], id="zero-scratch-space"),
    pytest.param({env_name("CODETEAM_LANDING"): "0"}, "swift", ["build", "--scratch-path=/s"], ["build", "--scratch-path=/s"], id="zero-scratch-equals"),
    pytest.param({env_name("CODETEAM_LANDING"): "0"}, "swift", ["test", "--build-path", "/b"], ["test", "--build-path", "/b"], id="zero-build-space"),
    pytest.param({env_name("CODETEAM_LANDING"): "0"}, "swift", ["test", "--build-path=/b"], ["test", "--build-path=/b"], id="zero-build-equals"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "xcodebuild", ["-scheme", "S", "-configuration", "Release", "-derivedDataPath", "/dd", "build"], ["-scheme", "S", "-configuration", "Release", "-derivedDataPath", "/dd", "build"], id="release"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "xcodebuild", ["-derivedDataPath=/dd", "build"], ["-derivedDataPath=/dd", "build"], id="xcode-equals"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "xcodebuild", ["-showBuildSettings", "-derivedDataPath", "/dd"], ["-showBuildSettings", "-derivedDataPath", "/dd"], id="xcode-info"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "swift", ["package", "--scratch-path", "/s"], ["package", "--scratch-path", "/s"], id="swift-package"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "xcodebuild", ["-scheme", "S", "build"], ["-scheme", "S", "build"], id="xcode-no-path"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "swift", ["build"], ["build"], id="swift-no-path"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "cargo", ["build", "--build-path", "/b"], ["build", "--build-path", "/b"], id="other-tool"),
    pytest.param({env_name("CODETEAM_LANDING"): "1"}, "swift", ["--verbose", "build", "--scratch-path", "/s"], ["--verbose", "build", "--scratch-path", "/w/DerivedData/landing-own"], id="swift-verb-after-option"),
])

def test_landing_build_path(env, name, args, expected):
    assert landing_build_path(env, name, args, lambda: "/w") == expected
