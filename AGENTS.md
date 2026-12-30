# Rules for AI agents

Read [docs/handoff.md](docs/handoff.md) before you run or change anything on a computer with a graphics card. It gives the first session, daily running, and the next tasks in order. [docs/progress.md](docs/progress.md) shows what has really been proved.

- **Never let the processor stand in for the card.** Use `--require-cuda` for any result about a card. Exit code 4 means that no card was used.
- **Never change a pass mark, grid or reference answer to get a pass.** Record the miss. Set new marks in [docs/pass-marks.md](docs/pass-marks.md) before the first run.
- **Keep the ordinary version working.** A changed routine sits beside the original, with a setting that switches back.
- **Change nothing about the computer.** No system, driver or CUDA upgrades, no new power mode, no stopping other programs. A person must agree to each installation that needs administrator rights.
- **Spend nothing.** No purchases, cloud services or paid tests.
- **Keep private details private.** Full reports stay in `work/`, which Git ignores. Never commit computer names, addresses, account names or home folders, or name the owner's computer model.
- **Never claim what was not measured.** "Compiles", "ran on the card", "right answer" and "faster" are four different claims.
- **Publish methods, not patents.** This project files no patents. Describe each new method, algorithm or speed-up in enough detail for someone else to rebuild it, with exact settings and measured results, so that nobody can patent it later. The policy is in the aircraft project's [guide](https://github.com/Jthora/the_sea_duck_project/blob/main/docs/prior-art/README.md). Code changed from OpenFOAM stays under OpenFOAM's licence, GPL-3.0.
- Run `bash tests/run_all.sh` before each commit. Commit and push only if the person you work for has agreed.
