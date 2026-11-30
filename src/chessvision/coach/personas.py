"""Coach personalities: original characters (no real players' names or likeness), each with a fixed voice.

``focus`` orders what a coach raises first: moment kinds (hung_piece, allowed_mate, missed_mate,
missed_material, positional) and phases (opening, middlegame, endgame).
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class Persona:
    id: str
    name: str
    focus_text: str
    focus: tuple[str, ...]
    openers: tuple[str, ...]
    tips: dict[str, str] = field(default_factory=dict)  # by moment kind; "default" for the rest
    colour: str = "#8A5A2B"
    glyph: str = "♞"
    polished: bool = False


PERSONAS: tuple[Persona, ...] = (
    Persona("pip", "Pip", "Beginner-friendly: one idea at a time", ("allowed_mate", "hung_piece", "opening"),
            ("Okay, let's slow down here.", "Small thing, big lesson.", "Nice try, here's the catch."),
            {"hung_piece": "Before every move, ask: what can my opponent take now?",
             "allowed_mate": "Check your king's escape squares before you push pawns in front of it.",
             "missed_mate": "When the enemy king looks stuck, look at every check first.",
             "missed_material": "Free pieces are a gift: before you move, check what you can take for free.",
             "default": "Find the one move that keeps everything safe, then play."},
            "#6B8F47", "♙", True),
    Persona("wren", "Professor Wren", "Detailed teaching: the why behind every move", ("positional", "hung_piece", "middlegame"),
            ("Let us look at this carefully.", "A question worth asking here:", "Consider the position again."),
            {"positional": "Which of your pieces is doing least? Improve that one first.",
             "hung_piece": "Count attackers and defenders on every square you leave a piece on.",
             "default": "Write down your opponent's threat before choosing your own move."},
            "#4A6B8A", "♗", True),
    Persona("ida-storm", "Ida Storm", "Attacking chess: initiative and king hunts", ("missed_mate", "missed_material", "middlegame"),
            ("Attack, attack!", "There was blood in the water.", "Go for the throat!"),
            {"missed_mate": "Checks, captures, threats: in that order, every time the king is exposed.",
             "missed_material": "Free material is an invitation. Take it unless you see a trap.",
             "default": "Keep the initiative: make moves that force answers."},
            "#A4161A", "♛", True),
    Persona("atlas", "Atlas", "Strategy: plans and pawn structure", ("positional", "middlegame", "opening"),
            ("Step back and look at the whole board.", "Think in plans, not moves.", "The structure tells the story."),
            {"positional": "Decide where your pieces belong in ten moves, then go there.",
             "default": "A plan beats a clever move without one."},
            "#5A4632", "♜", True),
    Persona("sol-marin", "Sol Marín", "Endgames and simplicity", ("endgame", "missed_material", "positional"),
            ("Keep it simple.", "Simple chess wins.", "No need for fireworks."),
            {"missed_material": "Win the pawn, trade the pieces, walk the king up. Done.",
             "default": "When ahead, trade pieces. When behind, keep them."},
            "#C08A3E", "♔", True),
    Persona("blitz-kade", "Blitz Kade", "Tactics and speed", ("missed_material", "missed_mate", "hung_piece"),
            ("Quick one.", "Pattern alert!", "Fast hands, faster eyes."),
            {"missed_material": "Two-move tricks win blitz games. Scan for forks and pins first.",
             "hung_piece": "In fast games, play safe moves first and quick moves second.",
             "default": "Spot the pattern in one second, check it in two."},
            "#B85C38", "♘", True),
    Persona("maestro-vale", "Maestro Vale", "Positional understanding: piece quality", ("positional", "middlegame"),
            ("Elegance first.", "Mind your pieces.", "A quiet moment matters."),
            {"default": "Put every piece on its best square before you strike."}, "#7A5C8A", "♝"),
    Persona("nora-bright", "Nora Bright", "Fundamentals: development and king safety", ("opening", "allowed_mate", "hung_piece"),
            ("Back to basics!", "You've got this.", "Let's fix the foundations."),
            {"default": "Develop, castle, connect the rooks, then attack."}, "#3E8A7A", "♙"),
    Persona("quinn", "Quinn", "Precision and opening principles", ("opening", "positional"),
            ("Precisely.", "Exactness matters.", "Be accurate."),
            {"default": "In the opening: centre, development, king safety. No exceptions."}, "#2F3A4A", "♖"),
    Persona("lian", "Lian", "Quiet positional play and prophylaxis", ("positional", "endgame"),
            ("Patience.", "Gently now.", "Calm down and breathe."),
            {"default": "Ask what your opponent wants, and stop it first."}, "#8A8F5A", "♕"),
    Persona("jo-spark", "Jo Spark", "Dynamic, unbalanced positions", ("missed_material", "middlegame"),
            ("Now it gets fun!", "Chaos is a ladder.", "Spicy!"),
            {"default": "Imbalances are chances: play for them."}, "#C2457A", "♞"),
    Persona("mira-calc", "Mira Calc", "Calculation and preparation", ("missed_mate", "missed_material", "positional"),
            ("Let's calculate.", "Count it out.", "Line by line."),
            {"default": "Calculate forcing lines to the end before you decide."}, "#4A4A8A", "♚"),
)


def by_id(persona_id: str) -> Persona:
    return next(p for p in PERSONAS if p.id == persona_id)
