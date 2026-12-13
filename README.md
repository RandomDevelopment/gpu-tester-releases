# RD GPU Tester

RD GPU Tester runs graphics card checks on x64 Windows. It can run FurMark, wait for the card to cool, and run miniZ for the mining duration you set. You can also run either workload on its own.

## Install and update

1. Open [GitHub Releases](https://github.com/RandomDevelopment/gpu-tester-releases/releases) and download the stable Setup EXE and its matching `.exe.sha256` file.
2. In PowerShell, run `Get-FileHash -Algorithm SHA256 -LiteralPath .\filename.exe` with the downloaded filename. Compare the entire hash with the first value in the checksum file. Stop if they differ.
3. Finish any current run and close the tester. Run Setup. When upgrading, keep the same installation scope, either all users or the current user.

If you use version 1.5.8 or earlier, run Setup manually once to switch update addresses. Afterward, use **Check for Updates** in the app.

Setup uses an existing verified PowerShell 7.6.6 or newer. If needed, it downloads and verifies the pinned Microsoft runtime for this app. FurMark and miniZ are separate downloads.

## Before opening the tester

Save other work first. On supported AMD cards, the tester can start driver repair automatically if it detects a driver problem. Cleanup and reinstall can require a restart.

Review the existing settings before leaving a bench unattended. An upgrade preserves startup preferences. **Run at Startup** opens the tester when you sign in to Windows. **Auto-run Test Sequence on Launch** starts a workload when the app opens.

Under **Settings > Benchmark**, review the durations and cooldown. For monitored AMD mining, **Max temperature cutoff** is off by default. Enable it and enter a temperature if you want the app to stop at a specific reading. Watch the card's temperature and cooling during the run.

The mining test uses a real mining pool and requires an internet connection. It uses the project's default payout wallet unless you enter your own BTC wallet in Settings. You can run FurMark alone to skip mining.
