#!/usr/bin/env python3
"""
Chess Positional Trainer - Position Generator

Reads a Lichess Elite Database PGN, picks random middlegame positions,
evaluates them with Stockfish, and generates rule-based explanations
for why one side is better.

Requirements:
    pip install python-chess tqdm

Usage:
    1. Download a PGN from https://database.nikonoel.fr/
    2. Update STOCKFISH_PATH to point to your Stockfish binary
    3. Update PGN_FILENAME to match your downloaded file
    4. Run:  python -I engine.py
    5. Copy the generated games.json to public/games.json
"""

from chess import pgn, Board, engine
from tqdm import tqdm
import chess
import random
import json
import sys
import os

# ============================================================
# CONFIGURATION - Update these for your setup
# ============================================================

# Path to your Stockfish binary
# Windows example: r"C:\Users\YourName\stockfish\stockfish-windows-x86-64-avx2.exe"
# Mac/Linux example: "/usr/local/bin/stockfish"
STOCKFISH_PATH = r"C:\Users\YourName\stockfish\stockfish.exe"

# PGN file to read (download from https://database.nikonoel.fr/)
PGN_FILENAME = "lichess_elite_2025-11.pgn"

# Number of positions to generate
NUM_POSITIONS = 1000

# Stockfish analysis depth (20 is a good balance of speed/accuracy)
ANALYSIS_DEPTH = 20

# ============================================================
# PIECE VALUES for material counting
# ============================================================
PIECE_VALUES = {
    chess.PAWN: 1,
    chess.KNIGHT: 3,
    chess.BISHOP: 3,
    chess.ROOK: 5,
    chess.QUEEN: 9,
}

PIECE_NAMES = {
    chess.PAWN: "pawn",
    chess.KNIGHT: "knight",
    chess.BISHOP: "bishop",
    chess.ROOK: "rook",
    chess.QUEEN: "queen",
}


def material_balance(board):
    """Calculate material advantage for White (positive = White ahead)."""
    balance = 0
    for piece_type, value in PIECE_VALUES.items():
        balance += len(board.pieces(piece_type, chess.WHITE)) * value
        balance -= len(board.pieces(piece_type, chess.BLACK)) * value
    return balance


def material_explanation(board):
    """Describe material imbalances using net balance."""
    explanations = []
    balance = material_balance(board)

    if abs(balance) >= 1:
        side = "White" if balance > 0 else "Black"
        diff = abs(balance)

        # Describe the net advantage in simple terms
        if diff >= 9:
            explanations.append(f"{side} is up a queen's worth of material (+{diff})")
        elif diff >= 5:
            explanations.append(f"{side} is up a rook's worth of material (+{diff})")
        elif diff >= 3:
            explanations.append(f"{side} is up a minor piece worth of material (+{diff})")
        else:
            explanations.append(f"{side} is up {diff} pawn(s) in material")

        # Note imbalances (e.g. bishop vs knight trade) only when material is unequal
        piece_diffs = []
        for piece_type in [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]:
            w_count = len(board.pieces(piece_type, chess.WHITE))
            b_count = len(board.pieces(piece_type, chess.BLACK))
            if w_count != b_count:
                name = PIECE_NAMES[piece_type]
                ahead_side = "White" if w_count > b_count else "Black"
                count_diff = abs(w_count - b_count)
                if count_diff == 1:
                    piece_diffs.append(f"{ahead_side} has an extra {name}")
                else:
                    piece_diffs.append(f"{ahead_side} has {count_diff} extra {name}s")

        # Only show piece breakdown if there's a real imbalance beyond pawns
        if len(piece_diffs) > 0:
            explanations.extend(piece_diffs[:2])

    elif abs(balance) == 0:
        # Check for imbalances that cancel out (e.g. bishop vs knight)
        imbalances = []
        for piece_type in [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]:
            w_count = len(board.pieces(piece_type, chess.WHITE))
            b_count = len(board.pieces(piece_type, chess.BLACK))
            if w_count != b_count:
                name = PIECE_NAMES[piece_type]
                ahead_side = "White" if w_count > b_count else "Black"
                count_diff = abs(w_count - b_count)
                if count_diff == 1:
                    imbalances.append(f"{ahead_side} has an extra {name}")
                else:
                    imbalances.append(f"{ahead_side} has {count_diff} extra {name}s")
        if len(imbalances) >= 2:
            explanations.append("Material is equal but imbalanced: " + ", ".join(imbalances[:2]))

    return explanations


def has_bishop_pair(board, color):
    """Check if a side has two bishops."""
    return len(board.pieces(chess.BISHOP, color)) >= 2


def bishop_pair_explanation(board):
    """Note which side has the bishop pair (when opponent doesn't)."""
    explanations = []
    w_pair = has_bishop_pair(board, chess.WHITE)
    b_pair = has_bishop_pair(board, chess.BLACK)
    if w_pair and not b_pair:
        explanations.append("White has the bishop pair")
    elif b_pair and not w_pair:
        explanations.append("Black has the bishop pair")
    return explanations


def find_passed_pawns(board, color):
    """Find passed pawns for a given color."""
    passed = []
    pawns = board.pieces(chess.PAWN, color)
    opp_pawns = board.pieces(chess.PAWN, not color)

    for sq in pawns:
        file = chess.square_file(sq)
        rank = chess.square_rank(sq)
        is_passed = True

        for opp_sq in opp_pawns:
            opp_file = chess.square_file(opp_sq)
            opp_rank = chess.square_rank(opp_sq)

            # Check if opponent pawn can block on same or adjacent files
            if abs(opp_file - file) <= 1:
                if color == chess.WHITE and opp_rank > rank:
                    is_passed = False
                    break
                elif color == chess.BLACK and opp_rank < rank:
                    is_passed = False
                    break

        if is_passed:
            file_name = chess.FILE_NAMES[file]
            rank_name = rank + 1
            passed.append(f"{file_name}{rank_name}")

    return passed


def pawn_structure_explanation(board):
    """Analyze pawn structure: passed pawns, doubled pawns, isolated pawns."""
    explanations = []

    # Passed pawns
    for color, name in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        passed = find_passed_pawns(board, color)
        for sq_name in passed:
            explanations.append(f"{name} has a passed pawn on {sq_name}")

    # Doubled pawns
    for color, name in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        pawns = board.pieces(chess.PAWN, color)
        files = [chess.square_file(sq) for sq in pawns]
        for f in set(files):
            count = files.count(f)
            if count >= 2:
                file_name = chess.FILE_NAMES[f]
                explanations.append(f"{name} has doubled pawns on the {file_name}-file")

    # Isolated pawns
    for color, name in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        pawns = board.pieces(chess.PAWN, color)
        files_with_pawns = set(chess.square_file(sq) for sq in pawns)
        for f in files_with_pawns:
            has_neighbor = False
            if f > 0 and (f - 1) in files_with_pawns:
                has_neighbor = True
            if f < 7 and (f + 1) in files_with_pawns:
                has_neighbor = True
            if not has_neighbor:
                file_name = chess.FILE_NAMES[f]
                explanations.append(f"{name} has an isolated pawn on the {file_name}-file")

    return explanations


def king_safety_explanation(board):
    """Assess king safety based on pawn shelter."""
    explanations = []

    for color, name in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        king_sq = board.king(color)
        if king_sq is None:
            continue

        king_file = chess.square_file(king_sq)
        king_rank = chess.square_rank(king_sq)

        # Only check pawn shelter if king is on ranks 1-2 (castled position)
        if color == chess.WHITE and king_rank > 1:
            continue
        if color == chess.BLACK and king_rank < 6:
            continue

        # Count friendly pawns near the king
        shelter_pawns = 0
        own_pawns = board.pieces(chess.PAWN, color)
        for f in range(max(0, king_file - 1), min(8, king_file + 2)):
            for sq in own_pawns:
                pf = chess.square_file(sq)
                pr = chess.square_rank(sq)
                if pf == f:
                    if color == chess.WHITE and pr in [1, 2, 3]:
                        shelter_pawns += 1
                    elif color == chess.BLACK and pr in [4, 5, 6]:
                        shelter_pawns += 1

        if shelter_pawns <= 1:
            explanations.append(f"{name}'s king has weak pawn shelter")

    return explanations


def open_file_control(board):
    """Check which side controls open/semi-open files with rooks."""
    explanations = []

    # Find open and semi-open files
    for f in range(8):
        w_pawns_on_file = any(
            chess.square_file(sq) == f for sq in board.pieces(chess.PAWN, chess.WHITE)
        )
        b_pawns_on_file = any(
            chess.square_file(sq) == f for sq in board.pieces(chess.PAWN, chess.BLACK)
        )

        is_open = not w_pawns_on_file and not b_pawns_on_file
        file_name = chess.FILE_NAMES[f]

        if is_open:
            # Check if either side has a rook on it
            for color, name in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
                rooks = board.pieces(chess.ROOK, color)
                for sq in rooks:
                    if chess.square_file(sq) == f:
                        explanations.append(
                            f"{name} controls the open {file_name}-file with a rook"
                        )
                        break

    return explanations


def center_control_explanation(board):
    """Check which side has stronger central presence."""
    center_squares = [chess.D4, chess.E4, chess.D5, chess.E5]
    extended_center = [chess.C3, chess.D3, chess.E3, chess.F3,
                       chess.C4, chess.F4, chess.C5, chess.F5,
                       chess.C6, chess.D6, chess.E6, chess.F6]

    explanations = []

    # Check for strong central knights
    for color, name in [(chess.WHITE, "White"), (chess.BLACK, "Black")]:
        knights = board.pieces(chess.KNIGHT, color)
        for sq in knights:
            if sq in center_squares:
                sq_name = chess.SQUARE_NAMES[sq]
                explanations.append(f"{name}'s knight is centralized on {sq_name}")

    return explanations


def suggest_plan(board, explanations):
    """Suggest a concrete plan based on the detected positional factors."""
    plans = []
    seen = set()  # avoid duplicate plan themes

    for exp in explanations:
        exp_lower = exp.lower()

        # Passed pawn plans
        if "passed pawn" in exp_lower and "passed" not in seen:
            seen.add("passed")
            if "white" in exp_lower:
                plans.append("Push and support the passed pawn toward promotion — use rooks behind it and clear the path.")
            else:
                plans.append("Advance the passed pawn — place a rook behind it and use the king to escort it in the endgame.")

        # Bishop pair plans
        if "bishop pair" in exp_lower and "bishop_pair" not in seen:
            seen.add("bishop_pair")
            plans.append("Open the position — trade pawns to create diagonals for the bishops. Avoid blocking the center.")

        # Material advantage plans
        if ("up a queen" in exp_lower or "up a rook" in exp_lower
                or "up a minor" in exp_lower or ("up" in exp_lower and "pawn" in exp_lower)):
            if "material" not in seen:
                seen.add("material")
                plans.append("Simplify by trading pieces — head toward an endgame where the extra material wins.")

        # Weak king shelter plans
        if "weak pawn shelter" in exp_lower and "king_attack" not in seen:
            seen.add("king_attack")
            if "white" in exp_lower:
                plans.append("Attack White's exposed king — open files toward it and bring heavy pieces (queen + rook) into the attack.")
            else:
                plans.append("Attack Black's exposed king — open lines toward the kingside and coordinate heavy pieces for an assault.")

        # Open file control plans
        if "controls the open" in exp_lower and "open_file" not in seen:
            seen.add("open_file")
            plans.append("Double rooks on the open file and penetrate to the 7th (or 2nd) rank to attack pawns and restrict the king.")

        # Centralized knight plans
        if "centralized" in exp_lower and "knight" in exp_lower and "outpost" not in seen:
            seen.add("outpost")
            plans.append("Use the strong central knight as a base for attack — it supports operations on both flanks from the center.")

        # Doubled pawns plans
        if "doubled pawns" in exp_lower and "doubled" not in seen:
            seen.add("doubled")
            plans.append("Target the doubled pawns — they can't protect each other. Pressure them with rooks and minor pieces.")

        # Isolated pawn plans
        if "isolated pawn" in exp_lower and "isolated" not in seen:
            seen.add("isolated")
            plans.append("Blockade the isolated pawn with a knight and pressure it — it has no neighboring pawns to defend it.")

        # Imbalanced material plans
        if "imbalanced" in exp_lower and "imbalance" not in seen:
            seen.add("imbalance")
            plans.append("Play to the strengths of your pieces — bishops prefer open positions, knights prefer closed ones.")

    # Limit to 2 most relevant plans
    return plans[:2]


def generate_explanation(board):
    """Generate a full positional explanation for a board position."""
    all_explanations = []

    all_explanations.extend(material_explanation(board))
    all_explanations.extend(bishop_pair_explanation(board))
    all_explanations.extend(pawn_structure_explanation(board))
    all_explanations.extend(king_safety_explanation(board))
    all_explanations.extend(open_file_control(board))
    all_explanations.extend(center_control_explanation(board))

    # Limit to the most important points (don't overwhelm)
    return all_explanations[:5]


def main():
    # Validate config
    if not os.path.exists(STOCKFISH_PATH):
        print(f"ERROR: Stockfish not found at: {STOCKFISH_PATH}")
        print("Please update STOCKFISH_PATH in engine.py to point to your Stockfish binary.")
        sys.exit(1)

    if not os.path.exists(PGN_FILENAME):
        print(f"ERROR: PGN file not found: {PGN_FILENAME}")
        print("Download one from https://database.nikonoel.fr/")
        print("Then update PGN_FILENAME in engine.py to match.")
        sys.exit(1)

    print(f"Opening Stockfish at: {STOCKFISH_PATH}")
    stock = engine.SimpleEngine.popen_uci(STOCKFISH_PATH)

    print(f"Reading PGN: {PGN_FILENAME}")
    raw = open(PGN_FILENAME, encoding="utf-8")

    games_data = {"games": []}
    skipped = 0

    for i in tqdm(range(NUM_POSITIONS), desc="Generating positions"):
        g = pgn.read_game(raw)
        if g is None:
            print(f"\nRan out of games in PGN after {i} positions.")
            break

        try:
            # Count the number of moves in the game
            moves = list(g.mainline_moves())
            length = len(moves)
            if length < 20:
                skipped += 1
                continue

            # Pick a random position from the middle of the game
            rand = random.randint(length // 3, 4 * length // 5)

            board = g.board()
            for j, move in enumerate(moves):
                if j >= rand:
                    break
                board.push(move)

            fen = board.fen()

            # Analyze with Stockfish
            info = stock.analyse(board, engine.Limit(depth=ANALYSIS_DEPTH))
            score = info["score"].relative

            # Skip mate scores (not useful for positional training)
            if score.is_mate():
                skipped += 1
                continue

            cp_score = score.score()

            # Generate rule-based explanation and suggested plan
            explanation = generate_explanation(board)
            plans = suggest_plan(board, explanation)

            games_data["games"].append({
                "fen": fen,
                "score": cp_score,
                "explanation": explanation,
                "plans": plans,
            })

        except Exception as e:
            skipped += 1
            continue

    stock.quit()

    print(f"\nGenerated {len(games_data['games'])} positions (skipped {skipped})")

    with open("games.json", "w") as outfile:
        json.dump(games_data, outfile)

    print(f"Saved to games.json ({os.path.getsize('games.json')} bytes)")
    print("Copy games.json to your project's public/ folder.")


if __name__ == "__main__":
    main()
