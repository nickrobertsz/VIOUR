# VIOUR

VIOUR finds out how one particular computer behaves and uses that to make programs faster on it. It measures instead of assuming: every idea, whether it comes from the search, from a hardware profile, from a paper or from a language model, is a candidate until an independent judge has checked its output and its time on this machine.

It is developed on one laptop, but nothing is written for that laptop. Devices are found when the program runs. What a machine cannot do is reported as unsupported.

## Start

```
cmake -S . -B build && cmake --build build
./viour.sh ui
```

The page opens in the browser. It is only reachable from this computer, and only with the key in the address that the command prints. The key is new after each start.

**Needed:** Linux, Python 3.10 or newer, CMake, a C++20 compiler, Vulkan headers, `bwrap` (bubblewrap).
**Used when present:** a Vulkan 1.3 driver, `glslang` (otherwise the shader files in `native/spirv` are used), systemd user sessions (limits for memory and processes), `libzstd`, the NVIDIA driver for CUDA.
Language models are optional.

## Emergency stop

```
./viour.sh stop
```

This ends every sandboxed program, the running job and the workers, and nothing can start until `./viour.sh resume`. It needs no interface and no AI session. If even that fails: `systemctl --user kill -s KILL viour.slice`. More in [docs/SUPERVISION.md](docs/SUPERVISION.md).

## Commands

| Command | What it does |
|---|---|
| `viour.sh characterize quick` (`standard`, `extended`) | measures the machine in about 5, 10 or 15 minutes and saves a profile |
| `viour.sh characterize extended --only dual` | only one part, here two graphics chips together |
| `viour.sh inspect FOLDER` | what a program is made of and whether VIOUR can work on it |
| `viour.sh optimize FOLDER --budget 120 --refs PAPER.pdf` | searches, judges and saves the result |
| `viour.sh fiveway FOLDER --refs ...` | compares search with and without profile and references |
| `viour.sh jobs`, `cancel`, `continue ID` | running and interrupted work |
| `viour.sh status`, `log -f`, `pause`, `resume`, `stop` | supervision |
| `viour.sh supervise` | lets the workers in `config/workers.json` do engineering tasks |

## Your own program

VIOUR can only optimise a program if it can tell a right result from a wrong one. That knowledge is an adapter: one JSON file that says how to build and run the program, which settings may change, and what counts as correct. Two examples are in `viour/adapters`; your own go into `config/adapters`. The original folder is never changed.

## Tests

`python3 tests/test_cards.py` checks the 28 parts written from task cards. `test_supervision.py`, `test_ledger.py`, `test_continuation.py`, `test_engineer.py`, `test_search.py`, `test_harness_clock.py` and `test_harness.py` (needs c-ray) in the same folder check the rest.

## Documents

- [How it measures, and what went wrong first](docs/MEASURING.md)
- [Applications, adapters and the judge](docs/APPLICATIONS.md)
- [Report of Campaign 01](docs/REPORT-C01.md)
- [Campaign 02, working notes](docs/CAMPAIGN-02.md)
- [Architecture](docs/ARCHITECTURE.md)
- [Supervision and emergency stop](docs/SUPERVISION.md)
- [Several agents and one shared context: measurements](docs/SHARED-CONTEXT-RESULTS.md)

## License

[MIT](LICENSE). Two parts belong to others and keep their own license: `patches/gna` (Linux driver, GPL-2.0-only, see `patches/gna/COPYING`) and `native/include/json.hpp` (nlohmann/json, MIT).

Tested on one laptop (Intel processor, NVIDIA graphics, Nobara Linux) and, for the workers, one PS4. Reports from other machines are welcome.
