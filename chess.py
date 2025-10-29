import pygame as p
import sys
import random
import os

# --- CONSTANTS ---
BOARD_WIDTH = BOARD_HEIGHT = 512
MOVE_LOG_PANEL_WIDTH = 250
MOVE_LOG_PANEL_HEIGHT = BOARD_HEIGHT
DIMENSION = 8
SQUARE_SIZE = BOARD_HEIGHT // DIMENSION
MAX_FPS = 60
AI_DELAY_MS = 500  # AI thinking delay

# --- COLORS ---
WHITE = (255, 255, 255)
BLACK = (0, 0, 0)
LIGHT_SQUARE = (240, 217, 181)
DARK_SQUARE = (181, 136, 99)
HIGHLIGHT_RGB = (255, 255, 0)  # use RGB here; we'll set alpha on the surface
TEXT_COLOR = (25, 25, 25)

# --- GAMESTATE CLASS ---
class GameState:
    def __init__(self):
        self.board = [
            ["bR", "bN", "bB", "bQ", "bK", "bB", "bN", "bR"],
            ["bp", "bp", "bp", "bp", "bp", "bp", "bp", "bp"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["--", "--", "--", "--", "--", "--", "--", "--"],
            ["wp", "wp", "wp", "wp", "wp", "wp", "wp", "wp"],
            ["wR", "wN", "wB", "wQ", "wK", "wB", "wN", "wR"]]

        self.whiteToMove = True
        self.moveLog = []
        # bound methods mapping
        self.moveFunctions = {'p': self.getPawnMoves, 'R': self.getRookMoves, 'N': self.getKnightMoves,
                              'B': self.getBishopMoves, 'Q': self.getQueenMoves, 'K': self.getKingMoves}

        self.whiteKingLocation = (7, 4)
        self.blackKingLocation = (0, 4)

        self.checkmate = False
        self.stalemate = False

        self.enpassantPossible = ()

        self.currentCastlingRights = CastlingRights(True, True, True, True)
        self.castlingRightsLog = [CastlingRights(self.currentCastlingRights.wks, self.currentCastlingRights.wqs,
                                                 self.currentCastlingRights.bks, self.currentCastlingRights.bqs)]

    def makeMove(self, move):
        """Update the board state based on a given move and flip the turn."""
        self.board[move.startRow][move.startCol] = "--"
        self.board[move.endRow][move.endCol] = move.pieceMoved
        self.moveLog.append(move)
        self.whiteToMove = not self.whiteToMove

        # Update King location
        if move.pieceMoved == 'wK':
            self.whiteKingLocation = (move.endRow, move.endCol)
        elif move.pieceMoved == 'bK':
            self.blackKingLocation = (move.endRow, move.endCol)

        # Handle Pawn Promotion
        if move.isPawnPromotion:
            promoted_piece = move.pieceMoved[0] + 'Q'  # Always promote to Queen for simplicity
            self.board[move.endRow][move.endCol] = promoted_piece

        # Handle En Passant
        if move.isEnpassantMove:
            # captured pawn sits on starting row of moving pawn and endCol
            if move.pieceMoved[0] == 'w':
                self.board[move.endRow + 1][move.endCol] = "--"
            else:
                self.board[move.endRow - 1][move.endCol] = "--"

        # Update enpassantPossible (set if 2-square pawn move was made)
        if move.pieceMoved[1] == 'p' and abs(move.startRow - move.endRow) == 2:
            self.enpassantPossible = ((move.startRow + move.endRow) // 2, move.startCol)
        else:
            self.enpassantPossible = ()

        # Handle Castling Move
        if move.isCastleMove:
            if move.endCol - move.startCol == 2:  # King-side castle
                # Rook from h to f (for that row)
                self.board[move.endRow][move.endCol - 1] = self.board[move.endRow][move.endCol + 1]
                self.board[move.endRow][move.endCol + 1] = "--"
            else:  # Queen-side castle
                self.board[move.endRow][move.endCol + 1] = self.board[move.endRow][move.endCol - 2]
                self.board[move.endRow][move.endCol - 2] = "--"

        self.updateCastlingRights(move)
        self.castlingRightsLog.append(CastlingRights(self.currentCastlingRights.wks, self.currentCastlingRights.wqs,
                                                     self.currentCastlingRights.bks, self.currentCastlingRights.bqs))

    def undoMove(self):
        """Revert the last move and reset game state."""
        if not self.moveLog:
            return

        move = self.moveLog.pop()
        self.board[move.startRow][move.startCol] = move.pieceMoved
        self.board[move.endRow][move.endCol] = move.pieceCaptured
        self.whiteToMove = not self.whiteToMove

        # Undo King location update
        if move.pieceMoved == 'wK':
            self.whiteKingLocation = (move.startRow, move.startCol)
        elif move.pieceMoved == 'bK':
            self.blackKingLocation = (move.startRow, move.startCol)

        # Undo en passant: put captured pawn back
        if move.isEnpassantMove:
            # Place captured pawn back behind the end square
            if move.pieceMoved[0] == 'w':
                self.board[move.endRow + 1][move.endCol] = 'bp'
            else:
                self.board[move.endRow - 1][move.endCol] = 'wp'
            self.board[move.endRow][move.endCol] = "--"
            self.enpassantPossible = (move.startRow, move.startCol)  # Reset to original en passant possible position

        # Reset enpassantPossible for the *next* previous move
        if self.moveLog:
            last_move = self.moveLog[-1]
            if last_move.pieceMoved[1] == 'p' and abs(last_move.startRow - last_move.endRow) == 2:
                self.enpassantPossible = ((last_move.startRow + last_move.endRow) // 2, last_move.startCol)
            else:
                self.enpassantPossible = ()
        else:
            self.enpassantPossible = ()

        # Undo castling rights
        if len(self.castlingRightsLog) > 1:
            self.castlingRightsLog.pop()
            newRights = self.castlingRightsLog[-1]
            self.currentCastlingRights = CastlingRights(newRights.wks, newRights.wqs, newRights.bks, newRights.bqs)

        # Undo castling move
        if move.isCastleMove:
            if move.endCol - move.startCol == 2:  # King-side
                # Move rook from f back to h (original position)
                self.board[move.endRow][move.endCol + 1] = self.board[move.endRow][move.endCol - 1]  # f to h
                self.board[move.endRow][move.endCol - 1] = "--"
            else:  # Queen-side
                # Move rook from d back to a (original position)
                self.board[move.endRow][move.endCol - 2] = self.board[move.endRow][move.endCol + 1]  # d to a
                self.board[move.endRow][move.endCol + 1] = "--"

        self.checkmate = False
        self.stalemate = False

    def updateCastlingRights(self, move):
        """Update castling rights when a King or Rook moves/is captured."""
        if move.pieceMoved == 'wK':
            self.currentCastlingRights.wks = False
            self.currentCastlingRights.wqs = False
        elif move.pieceMoved == 'bK':
            self.currentCastlingRights.bks = False
            self.currentCastlingRights.bqs = False

        def update_rook_rights(r, c):
            if r == 7:
                if c == 0:
                    self.currentCastlingRights.wqs = False
                elif c == 7:
                    self.currentCastlingRights.wks = False
            elif r == 0:
                if c == 0:
                    self.currentCastlingRights.bqs = False
                elif c == 7:
                    self.currentCastlingRights.bks = False

        # If a rook moved
        if move.pieceMoved[1] == 'R':
            update_rook_rights(move.startRow, move.startCol)

        # If a rook was captured
        if move.pieceCaptured != "--" and move.pieceCaptured[1] == 'R':
            update_rook_rights(move.endRow, move.endCol)

    def getValidMoves(self):
        """Generates all valid moves by ensuring the King is not left in check."""
        tempEnpassantPossible = self.enpassantPossible
        tempCastlingRights = CastlingRights(self.currentCastlingRights.wks, self.currentCastlingRights.wqs,
                                           self.currentCastlingRights.bks, self.currentCastlingRights.bqs)

        moves = self.getAllPossibleMoves()

        if self.whiteToMove:
            self.getCastleMoves(self.whiteKingLocation[0], self.whiteKingLocation[1], moves)
        else:
            self.getCastleMoves(self.blackKingLocation[0], self.blackKingLocation[1], moves)

        valid_moves = []
        for move in moves:
            self.makeMove(move)

            # after makeMove() the turn flips, so to check whether the player who just moved left own king in check
            if self.whiteToMove:
                king_r, king_c = self.blackKingLocation
            else:
                king_r, king_c = self.whiteKingLocation

            # If that king is not attacked, move is valid
            if not self.squareUnderAttack(king_r, king_c):
                valid_moves.append(move)

            self.undoMove()

        if len(valid_moves) == 0:
            if self.inCheck():
                self.checkmate = True
            else:
                self.stalemate = True
        else:
            self.checkmate = False
            self.stalemate = False

        self.enpassantPossible = tempEnpassantPossible
        self.currentCastlingRights = tempCastlingRights

        return valid_moves

    def inCheck(self):
        """Checks if the King of the current player is under attack."""
        if self.whiteToMove:
            return self.squareUnderAttack(self.whiteKingLocation[0], self.whiteKingLocation[1])
        else:
            return self.squareUnderAttack(self.blackKingLocation[0], self.blackKingLocation[1])

    def squareUnderAttack(self, r, c):
        """Checks if the square (r, c) is under attack by the opponent."""
        original_turn = self.whiteToMove
        self.whiteToMove = not self.whiteToMove
        oppMoves = self.getAllPossibleMoves()
        self.whiteToMove = original_turn
        for move in oppMoves:
            if move.endRow == r and move.endCol == c:
                return True
        return False

    def getAllPossibleMoves(self):
        """Generates all pseudolegal moves (ignoring checks)."""
        moves = []
        for r in range(DIMENSION):
            for c in range(DIMENSION):
                if self.board[r][c] == "--":
                    continue
                turn = self.board[r][c][0]
                if (turn == 'w' and self.whiteToMove) or (turn == 'b' and not self.whiteToMove):
                    piece = self.board[r][c][1]
                    # call bound function, fallback to lowercase (just in case)
                    if piece in self.moveFunctions:
                        self.moveFunctions[piece](r, c, moves)
                    elif piece.lower() in self.moveFunctions:
                        self.moveFunctions[piece.lower()](r, c, moves)
        return moves

    def getPawnMoves(self, r, c, moves):
        piece_color = self.board[r][c][0]
        direction = -1 if piece_color == 'w' else 1
        start_row = 6 if piece_color == 'w' else 1

        # 1-square push
        if 0 <= r + direction < DIMENSION and self.board[r + direction][c] == "--":
            moves.append(Move((r, c), (r + direction, c), self.board))
            # 2-square push
            if r == start_row and self.board[r + 2 * direction][c] == "--":
                moves.append(Move((r, c), (r + 2 * direction, c), self.board))

        # captures and en passant
        for col_offset in (-1, 1):
            end_c = c + col_offset
            end_r = r + direction
            if 0 <= end_c < DIMENSION and 0 <= end_r < DIMENSION:
                end_piece = self.board[end_r][end_c]
                if end_piece != "--" and end_piece[0] != piece_color:
                    moves.append(Move((r, c), (end_r, end_c), self.board))
                if (end_r, end_c) == self.enpassantPossible:
                    moves.append(Move((r, c), (end_r, end_c), self.board, isEnpassantMove=True))

    def getRookMoves(self, r, c, moves):
        piece_color = self.board[r][c][0]
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1)]
        self._getSlidingMoves(r, c, moves, directions, piece_color)

    def getBishopMoves(self, r, c, moves):
        piece_color = self.board[r][c][0]
        directions = [(-1, -1), (-1, 1), (1, -1), (1, 1)]
        self._getSlidingMoves(r, c, moves, directions, piece_color)

    def getQueenMoves(self, r, c, moves):
        piece_color = self.board[r][c][0]
        directions = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
        self._getSlidingMoves(r, c, moves, directions, piece_color)

    def _getSlidingMoves(self, r, c, moves, directions, piece_color):
        for dr, dc in directions:
            for i in range(1, DIMENSION):
                end_r, end_c = r + dr * i, c + dc * i
                if 0 <= end_r < DIMENSION and 0 <= end_c < DIMENSION:
                    end_piece = self.board[end_r][end_c]
                    if end_piece == "--":
                        moves.append(Move((r, c), (end_r, end_c), self.board))
                    elif end_piece[0] != piece_color:
                        moves.append(Move((r, c), (end_r, end_c), self.board))
                        break
                    else:
                        break
                else:
                    break

    def getKnightMoves(self, r, c, moves):
        piece_color = self.board[r][c][0]
        knight_moves = [(-2, -1), (-2, 1), (-1, -2), (-1, 2), (1, -2), (1, 2), (2, -1), (2, 1)]
        for dr, dc in knight_moves:
            end_r, end_c = r + dr, c + dc
            if 0 <= end_r < DIMENSION and 0 <= end_c < DIMENSION:
                end_piece = self.board[end_r][end_c]
                if end_piece == "--" or end_piece[0] != piece_color:
                    moves.append(Move((r, c), (end_r, end_c), self.board))

    def getKingMoves(self, r, c, moves):
        piece_color = self.board[r][c][0]
        king_moves = [(-1, -1), (-1, 0), (-1, 1), (0, -1), (0, 1), (1, -1), (1, 0), (1, 1)]
        for dr, dc in king_moves:
            end_r, end_c = r + dr, c + dc
            if 0 <= end_r < DIMENSION and 0 <= end_c < DIMENSION:
                end_piece = self.board[end_r][end_c]
                if end_piece == "--" or end_piece[0] != piece_color:
                    moves.append(Move((r, c), (end_r, end_c), self.board))

    def getCastleMoves(self, r, c, moves):
        if self.squareUnderAttack(r, c):
            return

        rights = self.currentCastlingRights
        is_white = self.whiteToMove

        # King-side
        if (is_white and rights.wks) or (not is_white and rights.bks):
            if self.board[r][c + 1] == "--" and self.board[r][c + 2] == "--":
                if not self.squareUnderAttack(r, c + 1) and not self.squareUnderAttack(r, c + 2):
                    moves.append(Move((r, c), (r, c + 2), self.board, isCastleMove=True))

        # Queen-side
        if (is_white and rights.wqs) or (not is_white and rights.bqs):
            if self.board[r][c - 1] == "--" and self.board[r][c - 2] == "--" and self.board[r][c - 3] == "--":
                if not self.squareUnderAttack(r, c - 1) and not self.squareUnderAttack(r, c - 2):
                    moves.append(Move((r, c), (r, c - 2), self.board, isCastleMove=True))


# --- CASTLING RIGHTS CLASS & MOVE CLASS (Simplified) ---
class CastlingRights:
    def __init__(self, wks, wqs, bks, bqs):
        self.wks = wks
        self.wqs = wqs
        self.bks = bks
        self.bqs = bqs


class Move:
    ranksToRows = {"1": 7, "2": 6, "3": 5, "4": 4, "5": 3, "6": 2, "7": 1, "8": 0}
    rowsToRanks = {v: k for k, v in ranksToRows.items()}
    filesToCols = {"a": 0, "b": 1, "c": 2, "d": 3, "e": 4, "f": 5, "g": 6, "h": 7}
    colsToFiles = {v: k for k, v in filesToCols.items()}

    def __init__(self, startSq, endSq, board, isEnpassantMove=False, isCastleMove=False):
        self.startRow, self.startCol = startSq
        self.endRow, self.endCol = endSq
        self.pieceMoved = board[self.startRow][self.startCol]
        # if en-passant move, the captured pawn isn't on end square
        if isEnpassantMove:
            self.pieceCaptured = board[self.startRow][self.endCol]
        else:
            self.pieceCaptured = board[self.endRow][self.endCol]
        self.isPawnPromotion = (self.pieceMoved == 'wp' and self.endRow == 0) or \
                               (self.pieceMoved == 'bp' and self.endRow == 7)
        self.isEnpassantMove = isEnpassantMove
        self.isCastleMove = isCastleMove
        self.moveID = self.startRow * 1000 + self.startCol * 100 + self.endRow * 10 + self.endCol

    def getChessNotation(self):
        if self.isCastleMove:
            # return O-O or O-O-O (files: king to g or c)
            if self.endCol == 6:
                return "O-O"
            else:
                return "O-O-O"
        return self.colsToFiles[self.startCol] + self.rowsToRanks[self.startRow] + \
               self.colsToFiles[self.endCol] + self.rowsToRanks[self.endRow]

    def __eq__(self, other):
        if isinstance(other, Move):
            return self.moveID == other.moveID
        return False


# --- AI LOGIC (Minimax with Alpha-Beta Pruning) ---
def findBestMoveMinMax(gs, validMoves):
    """
    Find the best move using minimax with alpha-beta pruning
    """
    global nextMove
    nextMove = None
    random.shuffle(validMoves)  # Add some randomness to equal-value moves
    minimax(gs, validMoves, 3, -float('inf'), float('inf'), not gs.whiteToMove)
    return nextMove

def minimax(gs, validMoves, depth, alpha, beta, isMaximizing):
    """
    Minimax algorithm with alpha-beta pruning
    """
    global nextMove
    if depth == 0:
        return evaluate(gs.board, gs.whiteToMove)
    
    # Get all possible moves
    moves = gs.getValidMoves()
    
    if isMaximizing:  # AI's turn (maximizing player)
        maxScore = -float('inf')
        for move in moves:
            gs.makeMove(move)
            nextMoves = gs.getValidMoves()
            score = minimax(gs, nextMoves, depth-1, alpha, beta, False)
            gs.undoMove()
            if score > maxScore:
                maxScore = score
                if depth == 3:  # Only update best move at root
                    nextMove = move
            # Alpha-beta pruning
            alpha = max(alpha, maxScore)
            if beta <= alpha:
                break
        return maxScore
    else:  # Human's turn (minimizing player)
        minScore = float('inf')
        for move in moves:
            gs.makeMove(move)
            nextMoves = gs.getValidMoves()
            score = minimax(gs, nextMoves, depth-1, alpha, beta, True)
            gs.undoMove()
            if score < minScore:
                minScore = score
                if depth == 3 and nextMove is None:  # Only set for the first move at root
                    # Set the first move if no better move found yet
                    pass
            # Alpha-beta pruning
            beta = min(beta, minScore)
            if beta <= alpha:
                break
        return minScore

def evaluate(board, isWhiteTurn):
    """
    Evaluate the board position
    Positive score favors white, negative favors black
    """
    if isWhiteTurn:  # AI is playing as white
        score = 0
        for r in range(DIMENSION):
            for c in range(DIMENSION):
                piece = board[r][c]
                if piece != "--":
                    piece_color = piece[0]
                    piece_type = piece[1]
                    
                    # Piece values
                    if piece_type == 'p':
                        score += 1
                    elif piece_type == 'N':
                        score += 3
                    elif piece_type == 'B':
                        score += 3
                    elif piece_type == 'R':
                        score += 5
                    elif piece_type == 'Q':
                        score += 9
                    elif piece_type == 'K':
                        score += 0  # King has no direct value in static evaluation
                    
                    # Positional bonuses (encourage development and center control)
                    if piece_color == 'w':  # If it's a white piece
                        # Encourage center control for white
                        if (r == 3 or r == 4) and (c == 3 or c == 4):
                            score += 0.2
                        # Encourage advancement of pawns for white
                        if piece_type == 'p':
                            score += (7 - r) * 0.1  # Bonus for advancing pawns
                    elif piece_color == 'b':  # If it's a black piece
                        # Penalize black pieces in white evaluation
                        if (r == 3 or r == 4) and (c == 3 or c == 4):
                            score -= 0.2
                        if piece_type == 'p':
                            score -= (r) * 0.1  # Penalize black pawns advancing
        return score
    else:  # AI is playing as black
        score = 0
        for r in range(DIMENSION):
            for c in range(DIMENSION):
                piece = board[r][c]
                if piece != "--":
                    piece_color = piece[0]
                    piece_type = piece[1]
                    
                    # Piece values (negative for white pieces, positive for black)
                    if piece_type == 'p':
                        if piece_color == 'b':
                            score += 1
                        else:
                            score -= 1
                    elif piece_type in ['N', 'B']:
                        if piece_color == 'b':
                            score += 3
                        else:
                            score -= 3
                    elif piece_type == 'R':
                        if piece_color == 'b':
                            score += 5
                        else:
                            score -= 5
                    elif piece_type == 'Q':
                        if piece_color == 'b':
                            score += 9
                        else:
                            score -= 9
                    # King is not scored directly
                    
                    # Positional bonuses (encourage development and center control)
                    if piece_color == 'b':  # If it's a black piece
                        # Encourage center control for black
                        if (r == 3 or r == 4) and (c == 3 or c == 4):
                            score += 0.2
                        # Encourage advancement of pawns for black
                        if piece_type == 'p':
                            score += r * 0.1  # Bonus for advancing pawns (black moves down)
                    elif piece_color == 'w':  # If it's a white piece
                        # Penalize white pieces in black evaluation
                        if (r == 3 or r == 4) and (c == 3 or c == 4):
                            score -= 0.2
                        if piece_type == 'p':
                            score -= (7 - r) * 0.1  # Penalize white pawns advancing
        return score

def findRandomMove(validMoves):
    """Picks a random valid move."""
    if validMoves:
        return random.choice(validMoves)
    return None


# --- PYGAME DRAWING & IMAGE LOADER ---
IMAGES = {}

# Unicode fallback map
UNICODE_PIECES = {
    'bR': '♜', 'bN': '♞', 'bB': '♝', 'bQ': '♛', 'bK': '♚', 'bp': '♟',
    'wR': '♖', 'wN': '♘', 'wB': '♗', 'wQ': '♕', 'wK': '♔', 'wp': '♙'
}

def loadPieceimages():
    """
    Robust loader:
    1) try exact filenames images/{piece}.png
    2) scan images/ for reasonable matches (supports patterns like Chess_rdt60.png)
    3) fallback to unicode (no crash)
    """
    global IMAGES
    pieces = ['bR', 'bN', 'bB', 'bQ', 'bK', 'bp',
              'wR', 'wN', 'wB', 'wQ', 'wK', 'wp']
    IMAGES = {}
    img_dir = os.path.join(os.getcwd(), "images")
    # collect filenames in images folder
    try:
        files = os.listdir(img_dir)
    except FileNotFoundError:
        files = []
    files_l = [f.lower() for f in files]

    # helper to attempt load
    def try_load(path):
        try:
            surf = p.image.load(path)
            return p.transform.scale(surf, (SQUARE_SIZE, SQUARE_SIZE))
        except Exception:
            return None

    # map piece type letters for heuristic matching (R,N,B,Q,K,p -> r,n,b,q,k,p)
    type_map = {'R': 'r', 'N': 'n', 'B': 'b', 'Q': 'q', 'K': 'k', 'p': 'p'}

    for piece in pieces:
        exact = os.path.join(img_dir, f"{piece}.png")
        loaded = try_load(exact)
        if loaded:
            IMAGES[piece] = loaded
            continue

        # heuristic search in files
        ptype = type_map[piece[1]]
        color = piece[0]  # 'b' or 'w'

        candidate = None
        for fname in files_l:
            # look for patterns like 'rdt' (rook dark), 'rlt' (rook light), 'chess_rdt60', 'black_rook', etc.
            if color == 'b':
                # try dark indicators
                if ptype + 'd' in fname or ptype + 'dt' in fname or 'dark' in fname or 'black' in fname:
                    if ptype in fname:
                        candidate = fname
                        break
                # fallback: filename contains both piece letter and 'd' somewhere
                if ptype in fname and ('d' in fname or 'dark' in fname or 'black' in fname):
                    candidate = fname
                    break
            else:
                # white -> look for 'l' or 'lt' or 'light' or 'white'
                if ptype + 'l' in fname or ptype + 'lt' in fname or 'light' in fname or 'white' in fname:
                    if ptype in fname:
                        candidate = fname
                        break
                if ptype in fname and ('l' in fname or 'light' in fname or 'white' in fname):
                    candidate = fname
                    break

        # looser fallback: any filename that contains the piece letter and maybe 'chess'
        if not candidate:
            for fname in files_l:
                if ptype in fname and 'chess' in fname:
                    candidate = fname
                    break

        if candidate:
            path = os.path.join(img_dir, files[files_l.index(candidate)])
            loaded = try_load(path)
            if loaded:
                IMAGES[piece] = loaded
                continue

        # final fallback – try to find any file containing the piece letter (dangerous but better than crash)
        if not candidate:
            for fname in files_l:
                if ptype in fname:
                    candidate = fname
                    break
        if candidate:
            path = os.path.join(img_dir, files[files_l.index(candidate)])
            loaded = try_load(path)
            if loaded:
                IMAGES[piece] = loaded
                continue

        # ultimate fallback: no image -> store None and we'll draw Unicode
        IMAGES[piece] = None
        print(f"Warning: no image found for {piece}. Tried exact '{piece}.png' and heuristic matches in images/")

    # Report filenames found for debugging
    if files:
        print("Images folder files detected:", files)
    else:
        print("Warning: 'images' folder not found or empty. Falling back to Unicode pieces.")

def drawPieces(screen, board):
    """
    Draws either the image for the piece (if loaded) or a Unicode fallback symbol.
    """
    font = p.font.SysFont("Arial", int(SQUARE_SIZE * 0.75), True, False)
    for r in range(DIMENSION):
        for c in range(DIMENSION):
            piece = board[r][c]
            if piece != "--":
                img = IMAGES.get(piece)
                if img:  # blit image
                    screen.blit(img, p.Rect(c * SQUARE_SIZE, r * SQUARE_SIZE, SQUARE_SIZE, SQUARE_SIZE))
                else:  # fallback to Unicode symbol
                    symbol = UNICODE_PIECES.get(piece, '?')
                    piece_color = BLACK if piece[0] == 'b' else WHITE
                    # draw shadow for white pieces so they remain visible on light squares
                    text_surface = font.render(symbol, True, piece_color)
                    if piece_color == WHITE:
                        shadow_surface = font.render(symbol, True, BLACK)
                        screen.blit(shadow_surface, (c * SQUARE_SIZE + 2, r * SQUARE_SIZE + 2))
                    text_rect = text_surface.get_rect(center=(c * SQUARE_SIZE + SQUARE_SIZE // 2,
                                                              r * SQUARE_SIZE + SQUARE_SIZE // 2))
                    screen.blit(text_surface, text_rect)


def drawGameState(screen, gs, validMoves, sqSelected):
    drawBoard(screen)
    highlightSquares(screen, gs, validMoves, sqSelected)
    drawPieces(screen, gs.board)
    drawMoveLog(screen, gs, p.font.SysFont("Arial", 16, False, False))
    drawGameStatus(screen, gs)


def drawBoard(screen):
    colors = [LIGHT_SQUARE, DARK_SQUARE]
    for r in range(DIMENSION):
        for c in range(DIMENSION):
            color = colors[(r + c) % 2]
            p.draw.rect(screen, color, p.Rect(c * SQUARE_SIZE, r * SQUARE_SIZE, SQUARE_SIZE, SQUARE_SIZE))


def highlightSquares(screen, gs, validMoves, sqSelected):
    if sqSelected != ():
        r, c = sqSelected
        if gs.board[r][c] != "--" and gs.board[r][c][0] == ('w' if gs.whiteToMove else 'b'):
            s = p.Surface((SQUARE_SIZE, SQUARE_SIZE), p.SRCALPHA)
            s.fill((*HIGHLIGHT_RGB, 100))  # RGBA with alpha
            screen.blit(s, (c * SQUARE_SIZE, r * SQUARE_SIZE))
            for move in validMoves:
                if move.startRow == r and move.startCol == c:
                    # small circle
                    center = (move.endCol * SQUARE_SIZE + SQUARE_SIZE // 2, move.endRow * SQUARE_SIZE + SQUARE_SIZE // 2)
                    p.draw.circle(screen, HIGHLIGHT_RGB, center, SQUARE_SIZE // 6)


def drawMoveLog(screen, gs, font):
    log_rect = p.Rect(BOARD_WIDTH, 0, MOVE_LOG_PANEL_WIDTH, MOVE_LOG_PANEL_HEIGHT)
    p.draw.rect(screen, LIGHT_SQUARE, log_rect)

    move_log = gs.moveLog
    move_texts = []

    for i in range(0, len(move_log), 2):
        moveString = f"{i // 2 + 1}. {move_log[i].getChessNotation()}"
        if i + 1 < len(move_log):
            moveString += f" {move_log[i + 1].getChessNotation()}"
        move_texts.append(moveString)

    padding = 5
    text_y = padding
    line_spacing = 4

    for move in move_texts:
        text_object = font.render(move, True, TEXT_COLOR)
        screen.blit(text_object, p.Rect(BOARD_WIDTH + padding, text_y, MOVE_LOG_PANEL_WIDTH, 20))
        text_y += text_object.get_height() + line_spacing
        if text_y > MOVE_LOG_PANEL_HEIGHT - 20:
            break


def drawGameStatus(screen, gs):
    font = p.font.SysFont("Arial", 24, True, False)

    status_rect = p.Rect(0, BOARD_HEIGHT, BOARD_WIDTH + MOVE_LOG_PANEL_WIDTH, 50)
    p.draw.rect(screen, (50, 50, 50), status_rect)

    text = ""
    if gs.checkmate:
        text = "CHECKMATE: " + ("Black wins" if gs.whiteToMove else "White wins")
    elif gs.stalemate:
        text = "STALEMATE (Draw)"
    else:
        text = ("White" if gs.whiteToMove else "Black") + " to move"
        if gs.inCheck():
            text += " (IN CHECK!)"

    text_object = font.render(text, True, WHITE)
    text_x = (BOARD_WIDTH + MOVE_LOG_PANEL_WIDTH - text_object.get_width()) // 2
    text_y = BOARD_HEIGHT + (status_rect.height - text_object.get_height()) // 2
    screen.blit(text_object, p.Rect(text_x, text_y, 0, 0))


# --- MAIN GAME LOOP ---
def main():
    p.init()
    screen = p.display.set_mode((BOARD_WIDTH + MOVE_LOG_PANEL_WIDTH, BOARD_HEIGHT + 50))
    p.display.set_caption("Pygame Chess")
    clock = p.time.Clock()

    gs = GameState()
    loadPieceimages()

    validMoves = gs.getValidMoves()
    moveMade = False

    # White = human, Black = AI
    playerOne = True
    playerTwo = False

    sqSelected = ()
    playerClicks = []

    move_log_font = p.font.SysFont("Arial", 16, False, False)

    # Non-blocking AI timer variables
    ai_thinking = False
    ai_start_time = 0

    running = True
    while running:
        isHumanTurn = (gs.whiteToMove and playerOne) or (not gs.whiteToMove and playerTwo)

        for e in p.event.get():
            if e.type == p.QUIT:
                running = False
                p.quit()
                sys.exit()

            # Mouse handler (works only when it's human's turn)
            if e.type == p.MOUSEBUTTONDOWN and isHumanTurn:
                location = p.mouse.get_pos()
                if location[0] < BOARD_WIDTH and location[1] < BOARD_HEIGHT:
                    col = location[0] // SQUARE_SIZE
                    row = location[1] // SQUARE_SIZE

                    # don't assume there's a piece; check
                    if gs.board[row][col] != "--":
                        piece_color = gs.board[row][col][0]
                    else:
                        piece_color = None

                    # Only allow selecting your own pieces
                    if piece_color and ((gs.whiteToMove and piece_color == 'w') or (not gs.whiteToMove and piece_color == 'b')):
                        if sqSelected == (row, col):  # deselect
                            sqSelected = ()
                            playerClicks = []
                        else:
                            sqSelected = (row, col)
                            playerClicks.append(sqSelected)

                    # If clicked on empty square while a square was already selected, treat as second click
                    elif sqSelected:
                        playerClicks.append((row, col))

                    if len(playerClicks) == 2:
                        move = Move(playerClicks[0], playerClicks[1], gs.board)
                        made = False
                        for validMove in validMoves:
                            if move == validMove:
                                gs.makeMove(validMove)
                                moveMade = True
                                sqSelected = ()
                                playerClicks = []
                                made = True
                                # start AI timer if next is AI
                                if not ((gs.whiteToMove and playerOne) or (not gs.whiteToMove and playerTwo)):
                                    # next is AI's turn
                                    ai_thinking = True
                                    ai_start_time = p.time.get_ticks()
                                break
                        if not made:
                            # invalid selection: keep only last selection
                            if gs.board[playerClicks[-1][0]][playerClicks[-1][1]] != "--":
                                sqSelected = playerClicks[-1]
                                playerClicks = [sqSelected]
                            else:
                                # clicked empty square, just reset to selection
                                playerClicks = [sqSelected] if sqSelected else []

            # Key handler always processed
            if e.type == p.KEYDOWN:
                if e.key == p.K_z:  # undo
                    gs.undoMove()
                    validMoves = gs.getValidMoves()
                    moveMade = False
                    ai_thinking = False
                if e.key == p.K_r:  # reset
                    gs = GameState()
                    validMoves = gs.getValidMoves()
                    sqSelected = ()
                    playerClicks = []
                    moveMade = False
                    ai_thinking = False

        # AI logic (Black)
        if not gs.checkmate and not gs.stalemate and not isHumanTurn:
            if not ai_thinking:
                ai_thinking = True
                ai_start_time = p.time.get_ticks()
            else:
                if p.time.get_ticks() - ai_start_time >= AI_DELAY_MS:
                    # Use the minimax algorithm for AI move
                    aiMove = findBestMoveMinMax(gs, validMoves)
                    if aiMove:
                        gs.makeMove(aiMove)
                        moveMade = True
                    else:
                        # Fallback to random move if no best move found
                        aiMove = findRandomMove(validMoves)
                        if aiMove:
                            gs.makeMove(aiMove)
                            moveMade = True
                    ai_thinking = False

        if moveMade:
            validMoves = gs.getValidMoves()
            moveMade = False

        # Drawing
        drawGameState(screen, gs, validMoves, sqSelected)

        clock.tick(MAX_FPS)
        p.display.flip()


if __name__ == '__main__':
    main()
