#!/bin/zsh
# Isolated predeployment compatibility lab for Intel Tahoe 26.7.5 (25G450).
# Does not use sudo, disable SIP, register launchd jobs or access calendars.
set -euo pipefail
cd "${0:A:h}/.."

translated="$(/usr/sbin/sysctl -in sysctl.proc_translated)"
[[ "$(/usr/bin/uname -m)" == "x86_64" && "${translated:-0}" == 0 ]] || {
  print -u2 -- "Requires an Intel Mac."
  exit 1
}
[[ "$(/usr/bin/sw_vers -productVersion)" == "26.7.5" &&
   "$(/usr/bin/sw_vers -buildVersion)" == "25G450" ]] || {
  print -u2 -- "Requires macOS Tahoe 26.7.5, exact build 25G450."
  exit 1
}
[[ "$(/usr/bin/id -u)" != "0" ]] || {
  print -u2 -- "Run as the standard GUI user, not as root."
  exit 1
}

if [[ -n "${DYLD_INSERT_LIBRARIES:-}" || -n "${EXS_V6_TEST_CHILD:-}" ||
      "${EXS_V6_EXPERIMENTAL_25G342:-}" == 1 || "${EXS_V6_EXPERIMENTAL_25G429:-}" == 1 ]]; then
  print -u2 -- "Use a clean shell without preloaded libraries or other lab settings."
  exit 1
fi

print -- "PHASE 1: portable regression tests"
/usr/bin/env python3 -m unittest discover -s tests -v

print -- "PHASE 2: Apple's unmodified Exchange-to-EventKit conversion in a synthetic isolated process"
/usr/bin/env python3 tools/isolated_eventkit_probe.py || {
  print -u2 -- "STOP: stock conversion changed or probe failed. Review output before building."
  exit 1
}

print -- "PHASE 3: build experimental artifacts restricted to the running build"
/bin/zsh tools/build.sh --experimental-25G450

print -- "PHASE 4: three fresh isolated subprocesses (normal, transient, mismatch)"
EXS_V6_EXPERIMENTAL_25G450=1 /usr/bin/env python3 tools/probe_coldboot.py

/usr/bin/shasum -a 256 build/experimental-25G450/libExchangeLastWeekdayFix.v6.dylib
print -- "ISOLATED_LAB_PASSED for 25G450. No live daemon or calendar was modified."
print -- "This lab does not check the live service or exercise rollback."
