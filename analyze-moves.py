#!/usr/bin/env python3
"""Postgame move-quality benchmark using unrestricted local Stockfish."""
import argparse
import json
import re
import statistics
import subprocess
from pathlib import Path


class Stockfish:
    def __init__(self, path, nodes):
        self.nodes = nodes
        self.proc = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                     text=True, bufsize=1)
        self.send('uci')
        self.until('uciok')
        self.send('setoption name Threads value 1')
        self.send('setoption name Hash value 32')
        self.send('setoption name UCI_LimitStrength value false')
        self.send('isready')
        self.until('readyok')

    def send(self, command):
        self.proc.stdin.write(command + '\n')
        self.proc.stdin.flush()

    def until(self, prefix):
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError('Stockfish exited before responding')
            if line.startswith(prefix):
                return line.strip()

    def new_game(self):
        self.send('ucinewgame')
        self.send('isready')
        self.until('readyok')

    def position(self, moves):
        self.send('position startpos' + (' moves ' + ' '.join(moves) if moves else ''))

    def legal_moves(self):
        self.send('go perft 1')
        legal = set()
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError('Stockfish exited during legal-move validation')
            if line.startswith('Nodes searched:'):
                return legal
            match = re.match(r'([a-h][1-8][a-h][1-8][qrbn]?):\s+1\s*$', line)
            if match:
                legal.add(match[1])

    def evaluate(self, moves, played=None):
        self.position(moves)
        if played is not None and played not in self.legal_moves():
            raise RuntimeError(f'Illegal recorded move {played} after {len(moves)} plies')
        self.send(f'go nodes {self.nodes}')
        score = None
        while True:
            line = self.proc.stdout.readline()
            if not line:
                raise RuntimeError('Stockfish exited while evaluating')
            if line.startswith('info depth '):
                match = re.search(r'\bscore (cp|mate) (-?\d+)', line)
                if match:
                    score = {'kind': match[1], 'value': int(match[2])}
            if line.startswith('bestmove '):
                if score is None:
                    raise RuntimeError('No evaluation returned')
                return score

    def close(self):
        self.send('quit')
        self.proc.wait(timeout=10)


def mate_sign(score):
    if score['kind'] != 'mate':
        return 0
    # A terminal mate-in-zero is a loss for the side to move.
    return 1 if score['value'] > 0 else -1


def metrics(rows):
    cp = [r['cpLoss'] for r in rows if r['cpLoss'] is not None]
    return {'moves': len(rows), 'cpComparableMoves': len(cp),
            'meanCpLoss': round(statistics.mean(cp), 1) if cp else None,
            'medianCpLoss': round(statistics.median(cp), 1) if cp else None,
            'loss50Plus': sum(x >= 50 for x in cp),
            'loss100Plus': sum(x >= 100 for x in cp),
            'loss200Plus': sum(x >= 200 for x in cp),
            'missedMateSignal': sum(r['missedMateSignal'] for r in rows),
            'enteredMateLossSignal': sum(r['enteredMateLossSignal'] for r in rows)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--stockfish', required=True)
    p.add_argument('--match', required=True)
    p.add_argument('--nodes', type=int, default=20000)
    p.add_argument('--out', required=True)
    args = p.parse_args()
    if args.nodes < 1000:
        p.error('--nodes must be at least 1000')
    match = json.loads(Path(args.match).read_text())
    engine = Stockfish(args.stockfish, args.nodes)
    results = []
    all_rows = []
    try:
        for game in match['games']:
            engine.new_game()
            moves = game['moves']
            values = [engine.evaluate(moves[:i], moves[i]) for i in range(len(moves))]
            term = game['termination']
            if term == 'checkmate':
                engine.position(moves)
                if engine.legal_moves():
                    raise RuntimeError(f'Game {game["game"]} reported mate with legal moves remaining')
            final = {'kind': 'mate', 'value': 0} if term == 'checkmate' else (
                engine.evaluate(moves) if term in ('safety-ply-cap','time-forfeit') else {'kind': 'cp', 'value': 0})
            values.append(final)
            rows = []
            for i, move in enumerate(moves):
                before, after = values[i], values[i+1]
                who = game['moveData'][i]['engine']
                loss = max(0, before['value'] + after['value']) if before['kind'] == after['kind'] == 'cp' else None
                rows.append({'ply': i+1, 'engine': who, 'move': move,
                             'beforeSideToMove': before, 'afterSideToMove': after,
                             'cpLoss': loss,
                             'missedMateSignal': mate_sign(before) == 1 and mate_sign(after) != -1,
                             'enteredMateLossSignal': mate_sign(before) != -1 and mate_sign(after) == 1})
            all_rows.extend(rows)
            results.append({'game': game['game'], 'moves': rows,
                            'study': metrics([r for r in rows if r['engine']=='study']),
                            'stockfish': metrics([r for r in rows if r['engine']=='stockfish'])})
            print(f"Analyzed game {game['game']} ({len(rows)} plies)", flush=True)
    finally:
        engine.close()
    result = {'method': f'Unrestricted Stockfish, {args.nodes} nodes/position, one thread. CP losses are nonnegative evaluation drops; mate evaluations counted separately.',
              'independentLegalityCheck': {'verifiedPlies': len(all_rows), 'method': 'Stockfish perft 1 before every recorded move'},
              'limitations': 'Shallow, finite-search estimates; not official move labels or a human-origin classifier. Scores depend on search and position.',
              'games': results,
              'study': metrics([r for r in all_rows if r['engine']=='study']),
              'stockfish': metrics([r for r in all_rows if r['engine']=='stockfish'])}
    Path(args.out).write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({'study': result['study'], 'stockfish': result['stockfish']}))


if __name__ == '__main__':
    main()
