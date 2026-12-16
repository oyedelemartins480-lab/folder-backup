<p align="center"><img src="assets/banner.svg" alt="folder-backup" width="100%"></p>

[![CI](https://github.com/oyedelemartins480-lab/folder-backup/actions/workflows/ci.yml/badge.svg)](https://github.com/oyedelemartins480-lab/folder-backup/actions/workflows/ci.yml) ![Python 3.10+](https://img.shields.io/badge/Python%203.10%2B-5eead4?style=flat&labelColor=0e131b) ![zero dependencies](https://img.shields.io/badge/zero%20dependencies-5eead4?style=flat&labelColor=0e131b) [![MIT](https://img.shields.io/badge/licence-MIT-8b98a9?style=flat)](LICENSE)

You don't need a backup until the day you really need one. `folder-backup` makes a dated zip of a folder, proves it can be read back, and clears out old ones.

```console
$ folder-backup run thesis backups --keep 5
Saved and verified thesis_20261216-152553.zip (0.4 KB, 2 files)

$ folder-backup run thesis backups --keep 5
No changes since the last backup.
```

The second run did nothing, because nothing had changed. You can schedule it every hour without filling your disk with identical zips.

## Install

```bash
pip install git+https://github.com/oyedelemartins480-lab/folder-backup
```

## Commands

```bash
folder-backup run ~/projects /media/usb/backups --keep 10
folder-backup list ~/projects /media/usb/backups
folder-backup verify /media/usb/backups/projects_20261216-090000.zip
folder-backup restore /media/usb/backups/projects_20261216-090000.zip ~/restored
```

Every backup is an ordinary zip. If you lose this tool, you can still open your files.

**Skipped by default:** `node_modules`, `__pycache__`, virtual environments, `.git`, caches and system clutter. Add more with `--skip "*.mp4"`. If you want Git history in the backup, push to a remote; that is what it is for.

**Schedule it** with cron on Linux or macOS:

```
0 * * * * folder-backup run ~/projects ~/backups --keep 24
```

On Windows, use Task Scheduler with the same command.

## Why you can trust the file

- Each file is hashed **before** it goes in. The finished zip is read back and every hash is compared. If a file changed during the copy, the run fails loudly.
- The zip is written as `.partial` and renamed at the end. If the power goes out, you get a leftover `.partial`, never a broken `.zip` that looks fine.
- `restore` only writes into an empty folder, so it can't replace newer work with older work.
- `--keep` only counts files this tool named. Your own `projects_holiday.zip` is safe.

A backup on the same disk only protects you from yourself. Send it to a USB drive or a synced folder too.

## Licence

MIT. See [LICENSE](LICENSE).

---

Built by [Martins Oyedele](https://wmars.live) in Lagos, Nigeria.
