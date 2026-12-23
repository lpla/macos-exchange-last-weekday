# macOS Exchange last-weekday recurrence bug

**Research and experimental patch; not a recommended system modification.**

On affected macOS installations, a monthly Microsoft Exchange meeting repeating on the **last Tuesday** can be imported into Apple Calendar as the **fifth Tuesday**, so occurrences in months with only four Tuesdays disappear. The same issue may affect other “last weekday” rules, but the confirmed example was Tuesday.

The core mismatch is `BYDAY=5TU` versus the expected `BYDAY=-1TU`. Apple EventKit expresses the last occurrence using `weekNumber = -1`, while an internal ExchangeSync representation uses ordinal `5` for “last”. The private `EXSEKRecurrenceUtils` consumer passes the ordinal through without normalization.

## Observed results

- Reproduced on an Intel Mac running **macOS Tahoe 26.7.1, build 25G241**. The missing-month symptom was also observed on a separate Mac running Sequoia, but that installation's precise build and private ABI were **not** validated.
- Static disassembly and an isolated invocation of Apple's private `EventKitDataConsumer` using synthetic properties confirmed that ordinal `5` reaches EventKit as `5` rather than `-1`.
- An experimental Objective-C **v6** library normalized the conversion in both directions (`5 → -1` on import, `-1 → 5` on export). On the tested Intel build, it was verified in the live Exchange daemon, after cold boots and during multiple recurring-series editing scenarios.
- The v6 library was later **fully uninstalled**. Apple's original Exchange service was restored; it synchronized non-recurring events after reboot with **System Integrity Protection (SIP) enabled**. This is a rollback verification, **not** evidence that Apple has fixed the last-weekday bug.
- On **27 October 2026**, an independently prepared v6 candidate was validated on the same Intel research Mac after upgrading to **macOS Tahoe 26.7.2, build `25G332`**. Both hooks were verified in the live Exchange daemon and again following a reboot. Previously missing Exchange recurrences reappeared after disabling and re-enabling the Exchange account to force reimport. The root-owned passive health monitor also registered after reboot. This is one-system experimental validation, not a general compatibility guarantee.
- On **10 November 2026**, the v6 candidate was validated in isolated subprocesses and then in the live Exchange service on an Intel Mac running **Tahoe 26.7.3, build `25G342`**. Both hooks were observed in process, the previously missing occurrences appeared in Apple Calendar, and the user confirmed that creating a new affected recurrence worked. A passive monitor reported `STATIC_OK`; the user subsequently confirmed correct calendar behaviour after reboot (no new post-reboot hook log was supplied).
- On **14 December 2026**, Tahoe 26.7.4 (`25G429`) passed all ten portable tests, the isolated converter and startup probes, and a successful live migration on the same Intel Mac. Both hooks and the health monitor were verified; the user confirmed existing and newly created affected recurrences and correct behaviour after reboot. No fresh post-reboot process log was supplied.
- On **23 December 2026**, Tahoe 26.7.5 (`25G450`) passed isolated and live validation on an Intel Mac. Both hooks were active after migration. The user confirmed that existing and new affected events worked after reboot.
- The checked-in Objective-C core retains the exact-build and private-ABI guards. The build script supports `25G241`, `25G332`, `25G342`, `25G429` and `25G450` on Intel, but **the machine-specific privileged deployment and recovery scripts are not public installers**. See the validation notes.
- No SIP-compatible automatic patch was developed. **Tahoe with OpenCore Legacy Patcher and Apple Silicon remain untested**.

See [technical findings](docs/FINDINGS.md) and [validation and limitations](docs/VALIDATION.md).

## Repository contents

- `src/`: Objective-C v6 experimental conversion patch and initialization hooks.
- `tools/build.sh`: accepts the five individually tested Intel macOS builds (`25G241`, `25G332`, `25G342`, `25G429`, `25G450`), embeds the exact current OS build in the runtime compatibility gate and ad-hoc-signs three **local research artifacts**; **does not install them**.
- `tools/isolated_eventkit_probe.py`: probes the unmodified private Apple converter in a separate local process with synthetic data; does not access a calendar account.
- `tools/probe_coldboot.py`: v6 isolated startup and bidirectional conversion tests with Apple private classes. It requires the experimental build artifacts and may crash an isolated process if Apple changes the private ABI.
- `tools/missing_occurrences.py`: optional local `.ics` placeholder generator. **Not a sync repair**. Do not import blindly; manual placeholders can become inaccurate or duplicate genuine appointments.
- `tests/`: portable tests for the ICS generator, build restrictions and lab selection.

**This repository intentionally does not include privileged installation scripts, a ready-to-run daemon deployment, Apple binaries, customer calendar data, or a packaged dylib.**

## Safe reproduction

Compare a non-sensitive Exchange test series repeating on the last Tuesday of each month in Outlook on the web and native Apple Calendar. Inspect the imported recurrence rule in Calendar: the affected representation is `5TU` instead of `-1TU`. Never edit real shared meeting series merely to test a workaround.

You can run the portable tests without changing a calendar:

```sh
python3 -m unittest discover -s tests -v
```

The isolated probes require the appropriate **macOS Intel build** and may crash their own process; they are not run by CI and are not needed for normal use.

### Experimental build (not installation)

On an Intel Mac running a tested build (`25G241`, `25G332`, `25G342`, `25G429` or `25G450`), with Xcode Command Line Tools:

```zsh
./tools/build.sh
```

The build script rejects every unapproved build and non-Intel machine. It creates three ad-hoc-signed dylibs under the ignored `build/` directory. Only `libExchangeLastWeekdayFix.v6.dylib` targets the running build; the other two are deliberately mismatched or fault-injected. **Never inject or deploy the test variants.** No system state is changed by the build command itself.

## Isolated compatibility lab for Tahoe 26.7.3

Tahoe 26.7.3 build `25G342` passed the isolated compatibility laboratory and subsequent live functional verification on one Intel research Mac. The repository includes the nonprivileged laboratory workflow:

```zsh
zsh tools/run-25g342-lab.sh
```

The script checks the running build and CPU, runs static tests, probes the **unmodified** Apple private converter with synthetic data, builds a distinctly labelled candidate in `build/experimental-25G342`, and exercises normal, delayed-initialization and intentionally incompatible candidates in fresh **isolated Python processes**. This procedure does **not** register a LaunchAgent, alter the Exchange daemon, modify calendars, change SIP, or install anything.

Isolated success alone does not establish compatibility with future builds. Before attempting any live deployment, verify the running build and ABI and separately review privileged installation, rollback, and system service changes. Never reuse an installer from an older macOS build.

### Live migration findings on Tahoe 25G342

The first attended migration of the existing 25G332 installation encountered a transient `xpcproxy` launch state and deliberately fell back to the native Apple Exchange service. A machine-specific recovery continuation then activated the signed 25G342 candidate, verified both hooks in the live process and enabled the health monitor. Existing and newly created affected recurring events were subsequently confirmed in Apple Calendar.

**The machine-specific migration and recovery scripts are deliberately excluded from this public repository:** they are not vetted as general-purpose installers and must not be reused on another Mac. See [validation details](docs/VALIDATION.md) for the evidence and remaining limitations.

## Isolated compatibility lab for Tahoe 26.7.4 (25G429)

Tahoe 26.7.4 build `25G429` passed isolated and live functional validation, including user-reported persistence after reboot, on one Intel research Mac. The separate laboratory remains available on the exact build:

```zsh
zsh tools/run-25g429-lab.sh
```

The lab first tests Apple's unmodified converter, then builds exact-build candidates in `build/experimental-25G429` and runs the normal, transient and deliberate-mismatch probes. It does not change the installed Exchange service or SIP. If the stock converter no longer reproduces the defect, stop and investigate rather than deploying a patch. The local migration succeeded without recovery; the privileged updater remains outside the public repository and is not a general-purpose installer.

## Tahoe 26.7.5 (25G450) validation

On 23 December 2026, the stock converter still returned 5 for the last Tuesday on one Intel Mac. The normal, transient and deliberate mismatch probes all passed. [Validation details](docs/VALIDATION.md#tahoe-2675-investigation-build-25g450) include the candidate digest and live migration results.

On a native Intel Mac running exactly 26.7.5 build `25G450`, use a regular user account with the Xcode Command Line Tools and Python 3 available.

```zsh
zsh tools/run-25g450-lab.sh
```

The lab checks Apple's converter with synthetic recurrence data first. If ordinal 5 already becomes -1, or any result differs from the previous baseline, it stops before compilation. Keep the output for review. On the known buggy baseline, it builds in `build/experimental-25G450`, verifies signatures, runs three isolated probes and prints the normal candidate's SHA-256 on success. A previous run's files do not establish success.

The standard build also accepts `25G450` and keeps its output separate from the lab. A successful lab run does not change ExchangeSync, calendar data or the installed monitor. An older library built for `25G429` will refuse activation on this build. Check affected meetings in Outlook on the web until live behaviour is verified.

## Workaround and warnings

Until Apple corrects the behavior, check the authoritative Exchange recurrence in Outlook on the web. Avoid editing affected series from macOS Calendar. The optional ICS generator produces separate static placeholders for missing dates; these require manual updates after any rescheduling, cancellation, or exception. Importing placeholders into iCloud may sync them to other devices and cause duplicates.

The v6 approach uses **private Apple APIs** and injection into a system synchronization service. Its validation required SIP to be disabled on a dedicated research Mac. **Do not disable SIP just to use this repository**, particularly on a managed or work computer. It is research code, not a supported fix, and a macOS update can change or invalidate the private ABI.

The issue was reported to Apple. No Feedback Assistant identifier or corporate event data is included here.

## License

Code in this repository is available under the [MIT License](LICENSE). Apple frameworks and system binaries are **not** included or licensed by this project.
