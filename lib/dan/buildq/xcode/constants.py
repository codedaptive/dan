"""swift-test-xcode's constants: its exit status for a form it cannot run, the compile cache, and its scheme text."""

from dan.buildq.folders import COMPILATION_CACHE

FALLBACK = 87

# Xcode's COMPILATION_CACHE_LIMIT_SIZE (measured 2026-10-23): once the cache passes the limit,
# new output goes to a fresh generation; the old one stays readable (what is still used is
# copied forward) and is deleted when the new one reaches the limit too. So the cache holds
# up to about twice the limit on disk. 40G keeps it under ~80 GB (Bob: 80 GB is acceptable),
# and one generation holds several full Swift builds (4.3 GB after GeniusLocusKit,
# PersistenceKit and the libraries they use).

LIB_TYPES = ("staticlib", "mh_object", "mh_dylib", "mh_execute")
SKIP_ENV = {"PWD", "OLDPWD", "SHLVL", "_", "PS1", "PS2", "PROMPT_COMMAND"}

SCHEME_XML = """<?xml version="1.0" encoding="UTF-8"?>
<Scheme LastUpgradeVersion = "2700" version = "1.7">
   <BuildAction parallelizeBuildables = "YES" buildImplicitDependencies = "YES">
      <BuildActionEntries>
{builds}
      </BuildActionEntries>
   </BuildAction>
   <TestAction buildConfiguration = "Debug" selectedDebuggerIdentifier = "" selectedLauncherIdentifier = "Xcode.IDEFoundation.Launcher.PosixSpawn" shouldUseLaunchSchemeArgsEnv = "NO">
      <EnvironmentVariables>
         <EnvironmentVariable key = "OS_ACTIVITY_DT_MODE" value = "NO" isEnabled = "YES">
         </EnvironmentVariable>
      </EnvironmentVariables>
      <Testables>
{tests}
      </Testables>
   </TestAction>
</Scheme>
"""
REF = 'BuildableIdentifier = "primary" BlueprintIdentifier = "{n}" BuildableName = "{n}" BlueprintName = "{n}" ReferencedContainer = "container:"'


def cache_path(ports):
    value = ports.env.get("MOOT_SWIFT_CAS")
    return str(ports.expand(value) if value else ports.home / COMPILATION_CACHE)
