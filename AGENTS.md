# Agent notes

- `make deps` sets up Poetry and decompiles the `ableton` framework from
  the local Live 12 install into `__ext__/`. `make check` type-checks
  against it, `make lint` runs ruff, `make fix` applies formatting and
  lint fixes, and `make test` runs the unit tests, which replace Live
  and the framework with stand-ins.
- Without a local Live install, type checking falls back to whatever is
  in `__ext__/System_MIDIRemoteScripts`, so errors can differ from a
  machine with Live installed. Never commit a decompile of Ableton's
  code, or add one as a submodule.
- The script only runs inside Live. Behavior of the `ableton`
  framework read from a decompile is unverified until it's tried in
  Live, so say which parts of a change haven't been tested there.
- `user.py` is the user's local configuration and is ignored by git.
