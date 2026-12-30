#include <algorithm>
#include <array>
#include <atomic>
#include <cctype>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <limits>
#include <mutex>
#include <random>
#include <sstream>
#include <string>
#include <thread>
#include <vector>
#ifdef SIRCO_POSITION_CANDIDATE
#include "position_weights.hpp"
#endif

// A small, original UCI chess engine for the partnered study environment.
// Board indexing is 0x88: a1=112, h8=7. White pieces are positive.
namespace {
constexpr int EMPTY = 0, PAWN = 1, KNIGHT = 2, BISHOP = 3,
              ROOK = 4, QUEEN = 5, KING = 6;
constexpr int WK = 1, WQ = 2, BK = 4, BQ = 8;
constexpr int INF = 32000, MATE = 30000, MAX_PLY = 128;
constexpr const char* START_FEN =
    "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";

struct Move {
    int from = -1, to = -1, promotion = 0;
    bool operator==(const Move& o) const {
        return from == o.from && to == o.to && promotion == o.promotion;
    }
    bool operator!=(const Move& o) const { return !(*this == o); }
};

struct Undo {
    int captured = 0, capturedSquare = -1;
    int castling = 0, ep = -1, halfmove = 0, fullmove = 1;
    uint64_t key = 0;
};

struct Board {
    std::array<int, 128> sq{};
    int side = 1, castling = WK | WQ | BK | BQ, ep = -1;
    int halfmove = 0, fullmove = 1;
    uint64_t key = 0;
    bool syntheticNull = false;
    std::vector<uint64_t> history;
};

std::array<std::array<uint64_t, 128>, 13> zobristPiece{};
uint64_t zobristSide = 0;
std::array<uint64_t, 16> zobristCastle{};
std::array<uint64_t, 8> zobristEp{};

uint64_t random64(std::mt19937_64& rng) { return rng(); }

void initZobrist() {
    std::mt19937_64 rng(0x534952434f434845ULL);
    for (auto& row : zobristPiece) for (auto& x : row) x = random64(rng);
    zobristSide = random64(rng);
    for (auto& x : zobristCastle) x = random64(rng);
    for (auto& x : zobristEp) x = random64(rng);
}

int pieceIndex(int p) { return p > 0 ? p : 6 - p; }
bool onBoard(int s) { return s >= 0 && s < 128 && (s & 0x88) == 0; }
int fileOf(int s) { return s & 7; }
int rowOf(int s) { return s >> 4; }
int signOf(int p) { return (p > 0) - (p < 0); }

uint64_t hashBoard(const Board& b) {
    uint64_t h = zobristCastle[b.castling];
    for (int s = 0; s < 128; ++s) {
        if (s & 0x88) { s += 7; continue; }
        int p = b.sq[s];
        if (p) h ^= zobristPiece[pieceIndex(p)][s];
    }
    if (b.side < 0) h ^= zobristSide;
    if (b.ep >= 0) h ^= zobristEp[fileOf(b.ep)];
    return h;
}

bool parseFen(Board& b, const std::string& fen) {
    b = Board{};
    std::istringstream in(fen);
    std::string placement, stm, castle, eps;
    if (!(in >> placement >> stm >> castle >> eps)) return false;
    int row = 0, file = 0;
    for (char c : placement) {
        if (c == '/') { if (file != 8 || ++row > 7) return false; file = 0; continue; }
        if (c >= '1' && c <= '8') { file += c - '0'; continue; }
        int p = 0;
        switch (std::tolower(static_cast<unsigned char>(c))) {
            case 'p': p = PAWN; break; case 'n': p = KNIGHT; break;
            case 'b': p = BISHOP; break; case 'r': p = ROOK; break;
            case 'q': p = QUEEN; break; case 'k': p = KING; break;
            default: return false;
        }
        if (file >= 8 || row >= 8) return false;
        b.sq[row * 16 + file++] = std::isupper(static_cast<unsigned char>(c)) ? p : -p;
    }
    if (row != 7 || file != 8) return false;
    b.side = stm == "w" ? 1 : stm == "b" ? -1 : 0;
    if (!b.side) return false;
    b.castling = 0;
    if (castle.find('K') != std::string::npos) b.castling |= WK;
    if (castle.find('Q') != std::string::npos) b.castling |= WQ;
    if (castle.find('k') != std::string::npos) b.castling |= BK;
    if (castle.find('q') != std::string::npos) b.castling |= BQ;
    b.ep = -1;
    if (eps != "-") {
        if (eps.size() != 2 || eps[0] < 'a' || eps[0] > 'h' || eps[1] < '1' || eps[1] > '8') return false;
        b.ep = (8 - (eps[1] - '0')) * 16 + eps[0] - 'a';
    }
    in >> b.halfmove >> b.fullmove;
    b.key = hashBoard(b);
    b.history.clear();
    b.history.push_back(b.key);
    return true;
}

std::string squareName(int s) {
    if (!onBoard(s)) return "??";
    return std::string(1, char('a' + fileOf(s))) + char('8' - rowOf(s));
}

std::string moveName(const Move& m) {
    std::string out = squareName(m.from) + squareName(m.to);
    if (m.promotion) out += m.promotion == QUEEN ? 'q' : m.promotion == ROOK ? 'r' : m.promotion == BISHOP ? 'b' : 'n';
    return out;
}

int parseSquare(const std::string& s) {
    if (s.size() != 2 || s[0] < 'a' || s[0] > 'h' || s[1] < '1' || s[1] > '8') return -1;
    return (8 - (s[1] - '0')) * 16 + (s[0] - 'a');
}

int findKing(const Board& b, int side) {
    int k = side * KING;
    for (int s = 0; s < 128; ++s) {
        if (s & 0x88) { s += 7; continue; }
        if (b.sq[s] == k) return s;
    }
    return -1;
}

bool attacked(const Board& b, int target, int bySide) {
    if (!onBoard(target)) return false;
    const int pawnFromA = target + (bySide == 1 ? 15 : -15);
    const int pawnFromB = target + (bySide == 1 ? 17 : -17);
    if (onBoard(pawnFromA) && b.sq[pawnFromA] == bySide * PAWN) return true;
    if (onBoard(pawnFromB) && b.sq[pawnFromB] == bySide * PAWN) return true;
    static constexpr int knightD[] = {-33,-31,-18,-14,14,18,31,33};
    for (int d : knightD) { int s = target + d; if (onBoard(s) && b.sq[s] == bySide * KNIGHT) return true; }
    static constexpr int kingD[] = {-17,-16,-15,-1,1,15,16,17};
    for (int d : kingD) { int s = target + d; if (onBoard(s) && b.sq[s] == bySide * KING) return true; }
    static constexpr int diag[] = {-17,-15,15,17};
    static constexpr int orth[] = {-16,-1,1,16};
    for (int d : diag) {
        for (int s = target + d; onBoard(s); s += d) {
            int p = b.sq[s];
            if (!p) continue;
            if (signOf(p) == bySide && (std::abs(p) == BISHOP || std::abs(p) == QUEEN)) return true;
            break;
        }
    }
    for (int d : orth) {
        for (int s = target + d; onBoard(s); s += d) {
            int p = b.sq[s];
            if (!p) continue;
            if (signOf(p) == bySide && (std::abs(p) == ROOK || std::abs(p) == QUEEN)) return true;
            break;
        }
    }
    return false;
}

bool inCheck(const Board& b, int side) {
    int k = findKing(b, side);
    return k >= 0 && attacked(b, k, -side);
}

void addPawnMove(std::vector<Move>& moves, int from, int to, int promotionRow) {
    if (rowOf(to) == promotionRow) {
        moves.push_back({from,to,QUEEN}); moves.push_back({from,to,ROOK});
        moves.push_back({from,to,BISHOP}); moves.push_back({from,to,KNIGHT});
    } else moves.push_back({from,to,0});
}

std::vector<Move> pseudoMoves(const Board& b, bool capturesOnly = false) {
    std::vector<Move> moves;
    moves.reserve(64);
    const int side = b.side;
    static constexpr int knightD[] = {-33,-31,-18,-14,14,18,31,33};
    static constexpr int kingD[] = {-17,-16,-15,-1,1,15,16,17};
    static constexpr int bishopD[] = {-17,-15,15,17};
    static constexpr int rookD[] = {-16,-1,1,16};
    for (int from = 0; from < 128; ++from) {
        if (from & 0x88) { from += 7; continue; }
        const int p = b.sq[from];
        if (!p || signOf(p) != side) continue;
        const int type = std::abs(p), row = rowOf(from);
        if (type == PAWN) {
            const int step = side == 1 ? -16 : 16;
            const int promoRow = side == 1 ? 0 : 7;
            for (int df : {-1,1}) {
                int to = from + step + df;
                if (!onBoard(to)) continue;
                if ((b.sq[to] && signOf(b.sq[to]) == -side) || to == b.ep) addPawnMove(moves, from, to, promoRow);
            }
            if (!capturesOnly) {
                int one = from + step;
                if (onBoard(one) && b.sq[one] == EMPTY) {
                    addPawnMove(moves, from, one, promoRow);
                    int startRow = side == 1 ? 6 : 1;
                    int two = from + step * 2;
                    if (row == startRow && b.sq[two] == EMPTY) moves.push_back({from,two,0});
                }
            }
        } else if (type == KNIGHT) {
            for (int d : knightD) {
                int to = from + d;
                if (onBoard(to) && (signOf(b.sq[to]) == -side || (!capturesOnly && b.sq[to] == EMPTY))) moves.push_back({from,to,0});
            }
        } else if (type == KING) {
            for (int d : kingD) {
                int to = from + d;
                if (onBoard(to) && (signOf(b.sq[to]) == -side || (!capturesOnly && b.sq[to] == EMPTY))) moves.push_back({from,to,0});
            }
            if (!capturesOnly && !inCheck(b, side)) {
                if (side == 1 && from == 116) {
                    if ((b.castling & WK) && b.sq[117] == 0 && b.sq[118] == 0 && b.sq[119] == ROOK &&
                        !attacked(b,117,-1) && !attacked(b,118,-1)) moves.push_back({116,118,0});
                    if ((b.castling & WQ) && b.sq[115] == 0 && b.sq[114] == 0 && b.sq[113] == 0 && b.sq[112] == ROOK &&
                        !attacked(b,115,-1) && !attacked(b,114,-1)) moves.push_back({116,114,0});
                } else if (side == -1 && from == 4) {
                    if ((b.castling & BK) && b.sq[5] == 0 && b.sq[6] == 0 && b.sq[7] == -ROOK &&
                        !attacked(b,5,1) && !attacked(b,6,1)) moves.push_back({4,6,0});
                    if ((b.castling & BQ) && b.sq[3] == 0 && b.sq[2] == 0 && b.sq[1] == 0 && b.sq[0] == -ROOK &&
                        !attacked(b,3,1) && !attacked(b,2,1)) moves.push_back({4,2,0});
                }
            }
        } else {
            auto slide = [&](const int* dirs, int count) {
                for (int i = 0; i < count; ++i) {
                    int d = dirs[i];
                    for (int to = from + d; onBoard(to); to += d) {
                        if (b.sq[to] == EMPTY) { if (!capturesOnly) moves.push_back({from,to,0}); }
                        else { if (signOf(b.sq[to]) == -side) moves.push_back({from,to,0}); break; }
                    }
                }
            };
            if (type == BISHOP || type == QUEEN) slide(bishopD,4);
            if (type == ROOK || type == QUEEN) slide(rookD,4);
        }
    }
    return moves;
}

Undo makeMove(Board& b, const Move& m) {
    Undo u;
    u.castling = b.castling; u.ep = b.ep; u.halfmove = b.halfmove; u.fullmove = b.fullmove; u.key = b.key;
    int p = b.sq[m.from];
    u.capturedSquare = m.to;
    u.captured = b.sq[m.to];
    if (std::abs(p) == PAWN && m.to == b.ep && b.sq[m.to] == EMPTY && fileOf(m.from) != fileOf(m.to)) {
        u.capturedSquare = m.to + (b.side == 1 ? 16 : -16);
        u.captured = b.sq[u.capturedSquare];
        b.sq[u.capturedSquare] = EMPTY;
    }
    b.sq[m.to] = p;
    b.sq[m.from] = EMPTY;
    if (m.promotion) b.sq[m.to] = b.side * m.promotion;
    if (std::abs(p) == KING && std::abs(m.to - m.from) == 2) {
        if (m.to > m.from) { b.sq[m.to - 1] = b.sq[m.to + 1]; b.sq[m.to + 1] = EMPTY; }
        else { b.sq[m.to + 1] = b.sq[m.to - 2]; b.sq[m.to - 2] = EMPTY; }
    }
    if (p == KING) b.castling &= ~(WK | WQ);
    if (p == -KING) b.castling &= ~(BK | BQ);
    if (m.from == 112 || m.to == 112) b.castling &= ~WQ;
    if (m.from == 119 || m.to == 119) b.castling &= ~WK;
    if (m.from == 0 || m.to == 0) b.castling &= ~BQ;
    if (m.from == 7 || m.to == 7) b.castling &= ~BK;
    b.ep = -1;
    if (std::abs(p) == PAWN && std::abs(m.to - m.from) == 32) b.ep = (m.to + m.from) / 2;
    b.halfmove = (std::abs(p) == PAWN || u.captured) ? 0 : b.halfmove + 1;
    if (b.side == -1) ++b.fullmove;
    b.side = -b.side;
    b.key = hashBoard(b);
    b.history.push_back(b.key);
    return u;
}

void unmakeMove(Board& b, const Move& m, const Undo& u) {
    b.side = -b.side;
    int moved = b.sq[m.to];
    if (m.promotion) moved = b.side * PAWN;
    if (std::abs(moved) == KING && std::abs(m.to - m.from) == 2) {
        if (m.to > m.from) { b.sq[m.to + 1] = b.sq[m.to - 1]; b.sq[m.to - 1] = EMPTY; }
        else { b.sq[m.to - 2] = b.sq[m.to + 1]; b.sq[m.to + 1] = EMPTY; }
    }
    b.sq[m.from] = moved;
    b.sq[m.to] = EMPTY;
    if (u.captured) b.sq[u.capturedSquare] = u.captured;
    b.castling = u.castling; b.ep = u.ep; b.halfmove = u.halfmove; b.fullmove = u.fullmove; b.key = u.key;
    if (!b.history.empty()) b.history.pop_back();
}

std::vector<Move> legalMoves(Board& b, bool capturesOnly = false) {
    std::vector<Move> legal;
    for (const Move& m : pseudoMoves(b,capturesOnly)) {
        int movingSide = b.side;
        Undo u = makeMove(b,m);
        bool ok = !inCheck(b,movingSide);
        unmakeMove(b,m,u);
        if (ok) legal.push_back(m);
    }
    return legal;
}

uint64_t perft(Board& b, int depth) {
    if (depth <= 0) return 1;
    uint64_t nodes = 0;
    for (const Move& m : legalMoves(b)) {
        Undo u = makeMove(b,m);
        nodes += perft(b,depth-1);
        unmakeMove(b,m,u);
    }
    return nodes;
}

bool validPosition(const Board& b) {
    int whiteKings=0, blackKings=0;
    for (int s=0;s<128;++s) {
        if (s&0x88) {s+=7;continue;}
        if (b.sq[s]==KING) ++whiteKings;
        if (b.sq[s]==-KING) ++blackKings;
        if (std::abs(b.sq[s])==PAWN && (rowOf(s)==0 || rowOf(s)==7)) return false;
    }
    if (whiteKings!=1 || blackKings!=1) return false;
    if (inCheck(b,1) && inCheck(b,-1)) return false;
    return true;
}

bool insufficientMaterial(const Board& b) {
    int minors=0, bishops=0, bishopColor=-1;
    bool sameBishopColor=true;
    for (int s=0;s<128;++s) {
        if (s&0x88) {s+=7;continue;}
        int p=b.sq[s], type=std::abs(p);
        if (!p || type==KING) continue;
        if (type==PAWN || type==ROOK || type==QUEEN) return false;
        if (type==KNIGHT) ++minors;
        if (type==BISHOP) {
            ++minors; ++bishops;
            int color=(fileOf(s)+rowOf(s))&1;
            if (bishopColor<0) bishopColor=color;
            else if (bishopColor!=color) sameBishopColor=false;
        }
    }
    if (minors<=1) return true;
    if (bishops==minors && sameBishopColor) return true;
    // Two knights against one king can produce mate, so do not declare a dead position.
    return false;
}

bool threefoldRepetition(const Board& b, int needed = 3) {
    if (b.syntheticNull) return false;
    if (b.history.size()<5) return false;
    int hits=0;
    int index=static_cast<int>(b.history.size())-1;
    int earliest=std::max(0,index-b.halfmove);
    for (int i=index;i>=earliest;i-=2) {
        if (b.history[static_cast<size_t>(i)]==b.key && ++hits>=needed) return true;
    }
    return false;
}

std::string fenString(const Board& b) {
    std::ostringstream out;
    for (int row=0;row<8;++row) {
        int empty=0;
        for (int file=0;file<8;++file) {
            int p=b.sq[row*16+file];
            if (!p) {++empty;continue;}
            if (empty) {out<<empty;empty=0;}
            char c=p>0?" pnbrqk"[p]:" pnbrqk"[-p];
            out<<(p>0?char(std::toupper(static_cast<unsigned char>(c))):c);
        }
        if (empty) out<<empty;
        if (row!=7) out<<'/';
    }
    out<<(b.side==1?" w ":" b ");
    if (!b.castling) out<<'-';
    else {
        if (b.castling&WK) out<<'K';
        if (b.castling&WQ) out<<'Q';
        if (b.castling&BK) out<<'k';
        if (b.castling&BQ) out<<'q';
    }
    out<<' '<<(b.ep<0?"-":squareName(b.ep))<<' '<<b.halfmove<<' '<<b.fullmove;
    return out.str();
}

int pieceValue(int p) {
    switch (std::abs(p)) { case PAWN: return 100; case KNIGHT: return 320; case BISHOP: return 335; case ROOK: return 500; case QUEEN: return 980; default: return 0; }
}

// Opening and middlegame fundamentals, from White's point of view.
int fundamentals(const Board& b) {
    int score = 0;
    for (int side : {1,-1}) {
        const int home = side == 1 ? 7 : 0, fwd = side == 1 ? -16 : 16;
        const int k = findKing(b,side);
        if (k < 0) continue;
        int v = 0, atHome = 0;
        if (b.sq[home*16+1] == side*KNIGHT) ++atHome;
        if (b.sq[home*16+6] == side*KNIGHT) ++atHome;
        if (b.sq[home*16+2] == side*BISHOP) ++atHome;
        if (b.sq[home*16+5] == side*BISHOP) ++atHome;
        v -= 18 * atHome;
        if (atHome >= 2 && b.sq[home*16+3] != side*QUEEN) v -= 25;
        const bool castled = rowOf(k) == home && (fileOf(k) >= 6 || fileOf(k) <= 2);
        const int rights = b.castling & (side == 1 ? (WK|WQ) : (BK|BQ));
        if (castled) {
            v += 40;
            for (int df = -1; df <= 1; ++df) {
                int s = k + fwd + df;
                if (onBoard(s) && b.sq[s] == side*PAWN) v += 10;
            }
        } else if (rights) v += 15;
        else v -= 30;
        score += side * v;
    }
    return score;
}

int mobility(const Board& b, int from) {
    static constexpr int dirs[] = {-17,-15,15,17,-16,-1,1,16};
    const int type = std::abs(b.sq[from]);
    const int first = type == ROOK ? 4 : 0, last = type == BISHOP ? 4 : 8;
    int count = 0;
    for (int i = first; i < last; ++i)
        for (int to = from + dirs[i]; onBoard(to); to += dirs[i]) {
            if (b.sq[to] && signOf(b.sq[to]) == signOf(b.sq[from])) break;
            ++count;
            if (b.sq[to]) break;
        }
    return count;
}

enum class EvaluationStyle { Balanced, Activity, Structure, KingSafety, Endgame };
EvaluationStyle evaluationStyle=EvaluationStyle::Balanced;

// Extra strategic evaluation terms. These change chess preferences, not
// intentional error rates, personal identity, or presentation timing.
int kingSafetyBonus(const Board& b, const int pawns[2][8], int side, int enemyForce) {
    int king=findKing(b,side);
    if(king<0 || enemyForce<700) return 0;
    const int own=side==1?0:1, forward=side==1?-16:16;
    int score=0;
    for(int df=-1;df<=1;++df) {
        int file=fileOf(king)+df;
        if(file<0 || file>7) continue;
        int near=king+forward+df, far=king+2*forward+df;
        if(onBoard(near) && b.sq[near]==side*PAWN) score+=14;
        else if(onBoard(far) && b.sq[far]==side*PAWN) score+=6;
        else score-=10;
        if(pawns[own][file]==0) score-=12;
    }
    // Taper king-shelter emphasis as the opposing attacking force disappears.
    return score*std::min(2800,enemyForce)/2800;
}

int evaluateBase(const Board& b) {
    int score = 0, materialNoPawns = 0, bishops[2] = {0,0};
    int pawns[2][8]{}, force[2]{};
    for (int s = 0; s < 128; ++s) {
        if (s & 0x88) { s += 7; continue; }
        int p = b.sq[s]; if (!p) continue;
        int side = signOf(p), type = std::abs(p), f = fileOf(s), row = rowOf(s);
        int rank = side == 1 ? 7 - row : row;
        int center = 7 - (std::abs(f * 2 - 7) + std::abs(rank * 2 - 7)) / 2;
        int positional = 0;
        if (type == PAWN) { positional = rank * 7 + center * 2; ++pawns[side == 1 ? 0 : 1][f]; }
        else if (type == KNIGHT) positional = center * 8;
        else if (type == BISHOP) { positional = center * 5; ++bishops[side == 1 ? 0 : 1]; materialNoPawns += 335; }
        else if (type == ROOK) { positional = (rank == 6 ? 14 : rank == 5 ? 6 : 0) + center; materialNoPawns += 500; }
        else if (type == QUEEN) { positional = center * 2; materialNoPawns += 980; }
        else if (type == KING) { positional = 0; }
        if (type == KNIGHT) materialNoPawns += 320;
        if (type != PAWN && type != KING) force[side==1?0:1] += pieceValue(p);
        if (type == BISHOP) positional += mobility(b,s) * (evaluationStyle==EvaluationStyle::Activity?7:4);
        else if (type == ROOK) positional += mobility(b,s) * (evaluationStyle==EvaluationStyle::Activity?4:2);
        if (evaluationStyle==EvaluationStyle::Activity && type==KNIGHT) positional += center*3;
        score += side * (pieceValue(p) + positional);
    }
    if (bishops[0] >= 2) score += 28;
    if (bishops[1] >= 2) score -= 28;
    for (int f = 0; f < 8; ++f) {
        if (pawns[0][f] > 1) score -= (evaluationStyle==EvaluationStyle::Structure?24:14) * (pawns[0][f] - 1);
        if (pawns[1][f] > 1) score += (evaluationStyle==EvaluationStyle::Structure?24:14) * (pawns[1][f] - 1);
    }
    for (int s = 0; s < 128; ++s) {
        if (s & 0x88) { s += 7; continue; }
        if (std::abs(b.sq[s]) != PAWN) continue;
        int side = signOf(b.sq[s]), f = fileOf(s), row = rowOf(s);
        const int own = side == 1 ? 0 : 1;
        bool isolated = (f == 0 || pawns[own][f-1] == 0) && (f == 7 || pawns[own][f+1] == 0);
        if (isolated) score -= side * (evaluationStyle==EvaluationStyle::Structure?23:13);
        bool passed = true;
        for (int es = 0; es < 128 && passed; ++es) {
            if (es & 0x88) { es += 7; continue; }
            if (b.sq[es] != -side * PAWN) continue;
            int ef = fileOf(es), er = rowOf(es);
            if (std::abs(ef - f) <= 1 && ((side == 1 && er < row) || (side == -1 && er > row))) passed = false;
        }
        if (passed) { int advancement = side == 1 ? 7-row : row; score += side * (advancement * advancement * (evaluationStyle==EvaluationStyle::Structure?4:3)); }
    }
    if (materialNoPawns >= 3200) score += fundamentals(b);
    if (evaluationStyle==EvaluationStyle::KingSafety) {
        for(int side:{1,-1}) score+=side*kingSafetyBonus(b,pawns,side,force[side==1?1:0]);
    }
    // In low-material positions, let the king approach the center.
    if (materialNoPawns < 1800) {
        for (int side : {1,-1}) {
            int k = findKing(b,side);
            if (k >= 0) {
                int f = fileOf(k), rank = side == 1 ? 7-rowOf(k) : rowOf(k);
                int center = 7 - (std::abs(f*2-7) + std::abs(rank*2-7)) / 2;
                score += side * center * (evaluationStyle==EvaluationStyle::Endgame?13:8);
                if(evaluationStyle==EvaluationStyle::Endgame) {
                    int bestDistance=8;
                    for(int s=0;s<128;++s) {
                        if(s&0x88){s+=7;continue;}
                        if(b.sq[s]==side*PAWN)
                            bestDistance=std::min(bestDistance,std::max(std::abs(fileOf(k)-fileOf(s)),std::abs(rowOf(k)-rowOf(s))));
                    }
                    // Encourage king assistance only when friendly pawns remain.
                    if(bestDistance<8) score+=side*(8-bestDistance)*3;
                }
            }
        }
    }
    return b.side * score;
}


// A compact position-only feature vector. Training labels are independent
// reference evaluations, not recorded player moves, ratings, or thinking times.
std::array<double,12> positionFeatures(const Board& b, int baseCp) {
    int counts[7]{}, material=0, activity=0;
    int pawns[2][8]{}, force[2]{};
    for(int s=0;s<128;++s) {
        if(s&0x88){s+=7;continue;}
        int p=b.sq[s],type=std::abs(p);if(!p)continue;
        int side=signOf(p),idx=side==1?0:1;
        counts[type]+=b.side*side;
        if(type==PAWN) ++pawns[idx][fileOf(s)];
        if(type>PAWN && type<KING){ material+=pieceValue(p);force[idx]+=pieceValue(p); }
        if(type==BISHOP || type==ROOK) activity+=b.side*side*mobility(b,s);
    }
    const double phase=std::min(1.0,material/6580.0);
    int safety=0,kingCenter=0;
    for(int side:{1,-1}) {
        safety+=b.side*side*kingSafetyBonus(b,pawns,side,force[side==1?1:0]);
        int k=findKing(b,side);
        if(k>=0) kingCenter+=b.side*side*(7-(std::abs(2*fileOf(k)-7)+std::abs(2*rowOf(k)-7))/2);
    }
    double base=baseCp/100.0;
    return {base,double(counts[PAWN]),double(counts[KNIGHT]),double(counts[BISHOP]),
            double(counts[ROOK]),double(counts[QUEEN]),
            b.side*fundamentals(b)/100.0*phase,activity/10.0,base*phase,
            safety/100.0,kingCenter*(1.0-phase),1.0};
}

int evaluate(const Board& b) {
    int base=evaluateBase(b);
#ifdef SIRCO_POSITION_CANDIDATE
    // Fit is specific to balanced evaluation. Other strategies are untouched.
    if(evaluationStyle==EvaluationStyle::Balanced) {
        auto x=positionFeatures(b,base);
        double residual=0;
        for(size_t i=0;i<x.size();++i) residual+=x[i]*POSITION_CORRECTION[i];
        base+=int(std::lround(100*std::clamp(residual,-2.5,2.5)));
    }
#endif
    return base;
}

struct TTEntry { uint64_t key = 0; Move best{}; int score = 0; int depth = -1; int bound = 0; };
std::vector<TTEntry> tt(1 << 20);
std::array<std::array<Move,2>,MAX_PLY> killers{};
int historyHeuristic[2][128][128]{};
std::atomic<bool> stopSearch{false};
std::mutex outputMutex;

int scoreToTT(int score, int ply) { return score > MATE - MAX_PLY ? score + ply : score < -MATE + MAX_PLY ? score - ply : score; }
int scoreFromTT(int score, int ply) { return score > MATE - MAX_PLY ? score - ply : score < -MATE + MAX_PLY ? score + ply : score; }

struct Searcher {
    uint64_t nodes = 0;
    std::chrono::steady_clock::time_point startedAt = std::chrono::steady_clock::now();
    std::chrono::steady_clock::time_point deadline = std::chrono::steady_clock::time_point::max();
    bool timed = false;
    uint64_t nodeLimit = 0;
    void checkStop() {
        if (nodeLimit && nodes >= nodeLimit) stopSearch.store(true);
        if ((nodes & 255) == 0 && timed && std::chrono::steady_clock::now() >= deadline) stopSearch.store(true);
    }
    int moveScore(const Board& b, const Move& m, const Move& ttMove, int ply) {
        if (m == ttMove) return 2'000'000;
        int victim = b.sq[m.to];
        if (std::abs(b.sq[m.from]) == PAWN && m.to == b.ep && victim == 0 && fileOf(m.from) != fileOf(m.to)) victim = -b.side * PAWN;
        if (victim || m.promotion) return 1'000'000 + pieceValue(victim) * 10 - pieceValue(b.sq[m.from]) + pieceValue(m.promotion) * 10;
        if (ply < MAX_PLY) {
            if (killers[ply][0] == m) return 900'000;
            if (killers[ply][1] == m) return 899'000;
        }
        return historyHeuristic[b.side == 1 ? 0 : 1][m.from][m.to];
    }
    void orderMoves(const Board& b, std::vector<Move>& moves, const Move& ttMove, int ply) {
        std::stable_sort(moves.begin(),moves.end(),[&](const Move& a,const Move& c){ return moveScore(b,a,ttMove,ply) > moveScore(b,c,ttMove,ply); });
    }
    int qsearch(Board& b, int alpha, int beta, int ply, int qply = 0) {
        ++nodes; checkStop();
        if (stopSearch.load() || ply >= MAX_PLY-1) return evaluate(b);
        bool check = inCheck(b,b.side);
        if (insufficientMaterial(b) || threefoldRepetition(b,2)) return 0;
        if (b.halfmove>=100) {
            if (!check) return 0;
            if (legalMoves(b).empty()) return -MATE+ply;
            return 0;
        }
        if (!check) {
            int stand = evaluate(b);
            if (stand >= beta) return beta;
            if (stand > alpha) alpha = stand;
            if (qply >= 12) return alpha;
        }
        std::vector<Move> moves = pseudoMoves(b,!check);
        orderMoves(b,moves,Move{},ply);
        bool any = false;
        for (const Move& m : moves) {
            int side = b.side;
            Undo u = makeMove(b,m);
            if (inCheck(b,side)) { unmakeMove(b,m,u); continue; }
            any = true;
            int score = -qsearch(b,-beta,-alpha,ply+1,qply+1);
            unmakeMove(b,m,u);
            if (stopSearch.load()) return alpha;
            if (score >= beta) return beta;
            if (score > alpha) alpha = score;
        }
        if (check && !any) return -MATE + ply;
        return alpha;
    }
    int search(Board& b, int depth, int alpha, int beta, int ply, bool allowNull = true) {
        ++nodes; checkStop();
        if (stopSearch.load()) return evaluate(b);
        if (ply >= MAX_PLY-1) return evaluate(b);
        bool check = inCheck(b,b.side);
        if (insufficientMaterial(b) || threefoldRepetition(b,2)) return 0;
        if (b.halfmove>=100) {
            if (!check) return 0;
            if (legalMoves(b).empty()) return -MATE+ply;
            return 0;
        }
        if (check) ++depth;
        if (depth <= 0) return qsearch(b,alpha,beta,ply);
        int originalAlpha = alpha;
        TTEntry& entry = tt[b.key & (tt.size()-1)];
        Move ttMove{};
        if (entry.key == b.key) {
            ttMove = entry.best;
            int ttScore = scoreFromTT(entry.score,ply);
            if (entry.depth >= depth) {
                if (entry.bound == 0) return ttScore;
                if (entry.bound == 1 && ttScore <= alpha) return ttScore;
                if (entry.bound == 2 && ttScore >= beta) return ttScore;
            }
        }
        if (allowNull && !check && depth >= 3 && std::abs(evaluate(b)) < MATE - 1000) {
            bool hasNonPawn = false;
            for (int s=0;s<128;++s) { if (s&0x88) {s+=7;continue;} if (signOf(b.sq[s])==b.side && std::abs(b.sq[s])>PAWN && std::abs(b.sq[s])<KING) {hasNonPawn=true;break;} }
            if (hasNonPawn) {
                int oldEp=b.ep; uint64_t oldKey=b.key; bool oldNull=b.syntheticNull;
                b.ep=-1; b.side=-b.side; b.syntheticNull=true; b.key=hashBoard(b);
                int score=-search(b,depth-1-2,-beta,-beta+1,ply+1,false);
                b.side=-b.side; b.ep=oldEp; b.syntheticNull=oldNull; b.key=oldKey;
                if (stopSearch.load()) return score;
                if (score>=beta) return beta;
            }
        }
        std::vector<Move> moves = pseudoMoves(b,false);
        orderMoves(b,moves,ttMove,ply);
        int bestScore = -INF; Move bestMove{}; int legal = 0;
        for (const Move& m : moves) {
            int side = b.side;
            bool capture = b.sq[m.to] != EMPTY || (std::abs(b.sq[m.from])==PAWN && m.to==b.ep);
            Undo u = makeMove(b,m);
            if (inCheck(b,side)) { unmakeMove(b,m,u); continue; }
            ++legal;
            int score;
            if (legal == 1) score = -search(b,depth-1,-beta,-alpha,ply+1);
            else {
                int reduction = (!check && depth >= 3 && legal >= 4 && !capture && !m.promotion) ? 1 : 0;
                score = -search(b,depth-1-reduction,-alpha-1,-alpha,ply+1);
                if (score > alpha && reduction) score = -search(b,depth-1,-alpha-1,-alpha,ply+1);
                if (score > alpha && score < beta) score = -search(b,depth-1,-beta,-alpha,ply+1);
            }
            unmakeMove(b,m,u);
            if (stopSearch.load()) return score;
            if (score > bestScore) { bestScore=score; bestMove=m; }
            if (score > alpha) alpha=score;
            if (alpha >= beta) {
                if (!capture && ply < MAX_PLY) {
                    if (killers[ply][0] != m) { killers[ply][1]=killers[ply][0]; killers[ply][0]=m; }
                    int& h=historyHeuristic[b.side==1?0:1][m.from][m.to];
                    h=std::min(200000,h+depth*depth);
                }
                break;
            }
        }
        if (!legal) return check ? -MATE + ply : 0;
        entry.key=b.key; entry.best=bestMove; entry.depth=depth; entry.score=scoreToTT(bestScore,ply);
        entry.bound=bestScore<=originalAlpha ? 1 : bestScore>=beta ? 2 : 0;
        return bestScore;
    }
};

std::mutex workerMutex;
std::thread worker;
void stopWorker() {
    stopSearch.store(true);
    if (worker.joinable()) worker.join();
}

Move parseMove(Board& b, const std::string& text) {
    if (text.size() < 4) return {};
    Move wanted{parseSquare(text.substr(0,2)),parseSquare(text.substr(2,2)),0};
    if (text.size() >= 5) {
        char c = std::tolower(static_cast<unsigned char>(text[4]));
        wanted.promotion = c=='q'?QUEEN:c=='r'?ROOK:c=='b'?BISHOP:c=='n'?KNIGHT:0;
    }
    for (const Move& m : legalMoves(b)) if (m == wanted) return m;
    return {};
}

void setPosition(Board& board, const std::string& cmd) {
    std::istringstream in(cmd);
    std::string token; in >> token; // position
    in >> token;
    Board next;
    if (token == "startpos") parseFen(next,START_FEN);
    else if (token == "fen") {
        std::string fen, part;
        for (int i=0;i<6 && in>>part;++i) { if (!fen.empty()) fen+=' '; fen+=part; }
        if (!parseFen(next,fen)) return;
    } else return;
    if (in >> token && token == "moves") {
        while (in >> token) { Move m=parseMove(next,token); if (m.from<0) break; makeMove(next,m); }
    }
    board=next;
}

void startGo(Board root, const std::string& command) {
    stopWorker();
    stopSearch.store(false);
    int depth=64, moveTime=-1, wtime=-1, btime=-1, winc=0, binc=0, movesToGo=30;
    uint64_t nodeLimit=0;
    std::istringstream in(command); std::string key; in>>key;
    while (in>>key) {
        int value=0;
        if (key=="infinite") { continue; }
        if (key=="nodes") { if (!(in>>nodeLimit)) break; continue; }
        if (!(in>>value)) break;
        if (key=="depth") depth=std::max(1,std::min(64,value));
        else if (key=="movetime") moveTime=std::max(1,value);
        else if (key=="wtime") wtime=value;
        else if (key=="btime") btime=value;
        else if (key=="winc") winc=value;
        else if (key=="binc") binc=value;
        else if (key=="movestogo") movesToGo=std::max(1,value);
    }
    int budget=moveTime;
    if (budget<0) {
        int remaining=root.side==1?wtime:btime;
        int inc=root.side==1?winc:binc;
        if (remaining>=0) {
            // Allocate actual calculation time and reserve a small clock margin.
            int reserve=std::min(50,remaining/10);
            int available=std::max(1,remaining-reserve);
            int64_t target=int64_t(remaining)/std::max(8,movesToGo)+int64_t(std::max(0,inc))*3/4;
            budget=static_cast<int>(std::max<int64_t>(1,std::min<int64_t>(available,std::min<int64_t>(remaining/3+1,target))));
        }
    }
    worker=std::thread([root,depth,budget,nodeLimit]() mutable {
        Searcher s;
        s.nodeLimit=nodeLimit;
        if (budget>0) { s.timed=true; s.deadline=std::chrono::steady_clock::now()+std::chrono::milliseconds(budget); }
        auto rootMoves=legalMoves(root);
        if(rootMoves.size()<=1) {
            std::lock_guard<std::mutex> lock(outputMutex);
            std::cout<<"bestmove "<<(rootMoves.empty()?"0000":moveName(rootMoves.front()))<<"\n"<<std::flush;
            return;
        }
        Move best=rootMoves.empty()?Move{}:rootMoves.front();
        for (int d=1;d<=depth && !stopSearch.load();++d) {
            int alpha=-INF,beta=INF;
            int localBest=-INF; Move localMove=best;
            auto moves=legalMoves(root); s.orderMoves(root,moves,best,0);
            for (const Move& m:moves) {
                if(s.timed && std::chrono::steady_clock::now()>=s.deadline) {stopSearch.store(true);break;}
                int side=root.side; Undo u=makeMove(root,m);
                if (inCheck(root,side)) {unmakeMove(root,m,u);continue;}
                int val=-s.search(root,d-1,-beta,-alpha,1);
                unmakeMove(root,m,u);
                if (stopSearch.load()) break;
                if (val>localBest) {localBest=val;localMove=m;}
                alpha=std::max(alpha,val);
            }
            if (stopSearch.load()) break;
            if (localBest == -INF) break;
            best=localMove;
            uint64_t elapsed=std::chrono::duration_cast<std::chrono::milliseconds>(std::chrono::steady_clock::now()-s.startedAt).count();
            std::lock_guard<std::mutex> lock(outputMutex);
            std::cout<<"info depth "<<d<<" score ";
            if (std::abs(localBest)>MATE-MAX_PLY) {
                int mate=localBest>0?(MATE-localBest+1)/2:-(MATE+localBest+1)/2;
                std::cout<<"mate "<<mate;
            } else std::cout<<"cp "<<localBest;
            std::cout<<" nodes "<<s.nodes<<" time "<<elapsed<<" pv "<<moveName(best)<<"\n"<<std::flush;
            if (std::abs(localBest)>MATE-MAX_PLY) break;
        }
        std::lock_guard<std::mutex> lock(outputMutex);
        std::cout<<"bestmove "<<(best.from<0?"0000":moveName(best))<<"\n"<<std::flush;
    });
}

} // namespace

int main() {
    initZobrist();
    Board board; parseFen(board,START_FEN);
    std::string line;
    while (std::getline(std::cin,line)) {
        if (line=="uci") {
#ifdef SIRCO_POSITION_CANDIDATE
            std::cout<<"id name Sirco Cheap Steak 0.3.3 position-evaluation candidate\n";
#else
            std::cout<<"id name Sirco Cheap Steak 0.3.2\n";
#endif
            std::cout<<"id author Sirco\noption name Style type combo default Balanced var Balanced var Activity var Structure var KingSafety var Endgame\nuciok\n"<<std::flush;
        } else if (line.rfind("setoption name Style value ",0)==0) {
            const std::string requested=line.substr(std::string("setoption name Style value ").size());
            EvaluationStyle next;
            if(requested=="Balanced") next=EvaluationStyle::Balanced;
            else if(requested=="Activity") next=EvaluationStyle::Activity;
            else if(requested=="Structure") next=EvaluationStyle::Structure;
            else if(requested=="KingSafety") next=EvaluationStyle::KingSafety;
            else if(requested=="Endgame") next=EvaluationStyle::Endgame;
            else { std::cout<<"info string unsupported Style\n"<<std::flush; continue; }
            stopWorker();
            evaluationStyle=next;
            std::fill(tt.begin(),tt.end(),TTEntry{});
            std::fill(&historyHeuristic[0][0][0],&historyHeuristic[0][0][0]+2*128*128,0);
            for(auto& k:killers) k={};
        } else if (line=="isready") {
            std::cout<<"readyok\n"<<std::flush;
        } else if (line.rfind("position ",0)==0) {
            stopWorker(); setPosition(board,line);
        } else if (line=="legalmoves") {
            auto moves=legalMoves(board);
            std::cout<<"info string legalmoves";
            for (const auto& m:moves) std::cout<<' '<<moveName(m);
            std::cout<<"\n"<<std::flush;
        } else if (line=="features") {
            stopWorker();
            auto values=positionFeatures(board,evaluateBase(board));
            std::cout<<"info string features";
            for(double v:values) std::cout<<' '<<v;
            std::cout<<"\n"<<std::flush;
        } else if (line=="evaluate") {
            std::cout<<"info string evaluation cp "<<evaluate(board)<<"\n"<<std::flush;
        } else if (line=="status") {
            auto moves=legalMoves(board);
            std::cout<<"info string status side "<<(board.side==1?"white":"black")
                     <<" check "<<(inCheck(board,board.side)?1:0)
                     <<" halfmove "<<board.halfmove
                     <<" insufficient "<<(insufficientMaterial(board)?1:0)
                     <<" legal "<<moves.size()<<"\n"<<std::flush;
        } else if (line=="fen") {
            std::cout<<"info string fen "<<fenString(board)<<"\n"<<std::flush;
        } else if (line.rfind("validatefen ",0)==0) {
            Board candidate;
            std::string fen=line.substr(12);
            bool ok=parseFen(candidate,fen) && validPosition(candidate);
            std::cout<<"info string validatefen "<<(ok?"valid":"invalid")<<"\n"<<std::flush;
        } else if (line.rfind("perft ",0)==0) {
            int depth=0;
            try { depth=std::stoi(line.substr(6)); } catch (...) { depth=-1; }
            if (depth<0 || depth>6) std::cout<<"info string perft error depth must be 0..6\n"<<std::flush;
            else { Board copy=board; uint64_t nodes=perft(copy,depth); std::cout<<"info string perft depth "<<depth<<" nodes "<<nodes<<"\n"<<std::flush; }
        } else if (line.rfind("go",0)==0) {
            startGo(board,line);
        } else if (line=="stop") {
            stopWorker();
        } else if (line=="ucinewgame") {
            stopWorker(); std::fill(tt.begin(),tt.end(),TTEntry{});
            std::fill(&historyHeuristic[0][0][0],&historyHeuristic[0][0][0]+2*128*128,0);
            for (auto& k:killers) k={};
            parseFen(board,START_FEN);
        } else if (line=="quit") {
            stopWorker(); break;
        }
    }
    stopWorker();
    return 0;
}
