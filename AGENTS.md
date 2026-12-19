# Working on alloworld-kits

For anyone, person or coding agent, changing this repository. README.md describes it.

- **Each library stands alone.** It imports only the standard library, itself and
  the packages its own `pyproject.toml` declares; never an app (`numbergoup`,
  `theforge`). `tests/test_independence.py` enforces it, and `task test:packages`
  installs each wheel alone and runs its tests.
- **Toolkit-free cores.** A Qt or Flet back end is an optional extra (`sketchkit[qt]`),
  imported only by the modules that draw with it.
- **One module per concern**, under about 400 lines; narrow interfaces.
- **Style:** PEP 8 at 99 columns, Google-style docstrings on everything public, typed
  (mypy, tests included). A suppression names its code and says why:
  `# noqa: S608 - names from constants, never input  # nosec B608`.
- **Security:** `sealbox` is the only crypto, and its `Format` values are an app's: never
  change them in a way that stops old data opening. `secrets`, not `random`, for
  anything secret. No network calls.
- **Tests** come with every change, through the public interface, with no network.
- **Checks:** `task fix`, then `task check` before every commit; CI runs the same.
- **Commits:** a short summary line, then what changed and why, written to a file and
  committed with `git commit -F <file>`.
- **Versions** have three parts, [Full Release].[Major Update].[Minor Update]
  (`0.4.8`), and never a fourth; Full Release stays 0 until a library is finished. Each
  library has its own: a change apps must adapt to bumps its Major Update (their version
  ranges stop before the next one); anything else, new features included, bumps the
  Minor Update. The repository's tag is its own count: a release that adds or changes
  something bumps the tag's Major Update, one that only fixes bumps its Minor. Each
  part goes up to 99.
- **Releases:** bump the changed libraries' versions, commit, then tag `vX.Y.Z`. Apps pin
  the tag, so a pushed tag must never move.
