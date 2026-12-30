# Sirco Cheap Steak

An original C++ chess engine with a local Node.js service and playable web demo for **clearly disclosed AI opponents**.

## Quick start

Requirements: a C++17 compiler, Make, and Node.js 20+.

```bash
make
npm start
```

Open [http://127.0.0.1:8766](http://127.0.0.1:8766) to play a real 5+0 match.

The engine is also available as a standalone UCI executable at `build/sirco-cheap-steak`.

## Features

- Standard chess with legal-move generation, iterative search and real clocks.
- Provisional reference-Elo profiles, five explicit strategic preferences, and optional disclosed pacing with clock protection.
- Local HTTP API, persistent game history and completed-game replay.
- Separate experimental evaluation-learning candidates (`make candidate` and `make position-candidate`).

## Project layout

| Directory | Contents |
|---|---|
| [src/engine](src/engine/) | C++ engine and experimental evaluation candidate |
| [src/service](src/service/) | Local Node.js API, configuration and UCI adapter |
| [web](web/) | Playable chess interface |
| [tests](tests/) | Verification scripts |
| [scripts](scripts/) | Reference matches, analysis and evaluation fitting |
| [benchmarks](benchmarks/) | Recorded matches and reproducible analysis data |
| [docs](docs/) | API, operation guide and optional benchmark notes |

## Documentation

- [Operation and integration guide](docs/guide.md)
- [Benchmark notes](docs/benchmarks/)
- [Position-evaluation training and held-out tests](docs/benchmarks/position-learning.md)
- [Research and limitations](docs/research.md)

Run `npm test` for the presentation-budget arithmetic checks and `python3 tests/verify-evaluation-styles.py` after building for the chess-evaluation regression checks. The full reference benchmarks use real match clocks, and Stockfish is a separate optional dependency. Previously measured ratings remain provisional; the alternate strategies are not independently calibrated.

The service listens on loopback by default and requires explicit AI-opponent acknowledgment. It does not automate external chess accounts.
