"""Coach personalities: original characters (no real players' names or likeness), each with a fixed voice.

``focus`` orders what a coach raises first: moment kinds (hung_piece, allowed_mate, missed_mate,
missed_material, positional) and phases (opening, middlegame, endgame). ``tips`` hold the coach's own advice
for each kind of mistake, so the same coach always says the same thing about the same mistake.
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
    polished: bool = True


PERSONAS: tuple[Persona, ...] = (
    Persona("pip", "Pip", "Beginner-friendly: one idea at a time", ("allowed_mate", "hung_piece", "opening"),
            ("Okay, let's slow down here.", "Small thing, big lesson.", "Nice try, here's the catch."),
            {"hung_piece": "Before every move, ask: what can my opponent take now?",
             "allowed_mate": "Check your king's escape squares before you push pawns in front of it.",
             "missed_mate": "When the enemy king looks stuck, look at every check first.",
             "missed_material": "Free pieces are a gift: before you move, check what you can take for free.",
             "positional": "Put your pieces where they can see the most squares.",
             "default": "Find the one move that keeps everything safe, then play."}, "#6B8F47", "♙"),
    Persona("wren", "Professor Wren", "Detailed teaching: the why behind every move", ("positional", "hung_piece", "middlegame"),
            ("Let us look at this carefully.", "A question worth asking here:", "Consider the position again."),
            {"hung_piece": "Count attackers and defenders on every square you leave a piece on.",
             "allowed_mate": "Ask what your opponent's most forcing move is, every single turn.",
             "missed_mate": "List every check, then every capture: the answer was in that list.",
             "missed_material": "Which of their pieces is loose? Loose pieces drop off.",
             "positional": "Which of your pieces is doing least? Improve that one first.",
             "default": "Write down your opponent's threat before choosing your own move."}, "#4A6B8A", "♗"),
    Persona("ida-storm", "Ida Storm", "Attacking chess: initiative and king hunts", ("missed_mate", "missed_material", "middlegame"),
            ("Attack, attack!", "There was blood in the water.", "Go for the throat!"),
            {"hung_piece": "Attack with every piece, but never leave one behind as a free snack.",
             "allowed_mate": "Even attackers need a king that breathes: one escape square can save the game.",
             "missed_mate": "Checks, captures, threats: in that order, every time the king is exposed.",
             "missed_material": "Free material is an invitation. Take it unless you see a trap.",
             "positional": "Open lines towards the king before you open them anywhere else.",
             "default": "Keep the initiative: make moves that force answers."}, "#A4161A", "♛"),
    Persona("atlas", "Atlas", "Strategy: plans and pawn structure", ("positional", "middlegame", "opening"),
            ("Step back and look at the whole board.", "Think in plans, not moves.", "The structure tells the story."),
            {"hung_piece": "A plan with a missing piece is no plan: secure your pieces first.",
             "allowed_mate": "No plan matters if the king is unsafe: fix that first.",
             "missed_mate": "Plans can wait when there is a forced win: always check for one.",
             "missed_material": "Material won is a plan completed: take it when it is safe.",
             "positional": "Decide where your pieces belong in ten moves, then go there.",
             "default": "A plan beats a clever move without one."}, "#5A4632", "♜"),
    Persona("sol-marin", "Sol Marín", "Endgames and simplicity", ("endgame", "missed_material", "positional"),
            ("Keep it simple.", "Simple chess wins.", "No need for fireworks."),
            {"hung_piece": "Simple rule: a piece that is not defended is a piece you lend to your opponent.",
             "allowed_mate": "When you are winning, play the safe move. Always.",
             "missed_mate": "The simplest win is mate. Look for it before anything clever.",
             "missed_material": "Win the pawn, trade the pieces, walk the king up. Done.",
             "positional": "Activate the king in the endgame: it is a strong piece there.",
             "default": "When ahead, trade pieces. When behind, keep them."}, "#C08A3E", "♔"),
    Persona("blitz-kade", "Blitz Kade", "Tactics and speed", ("missed_material", "missed_mate", "hung_piece"),
            ("Quick one.", "Pattern alert!", "Fast hands, faster eyes."),
            {"hung_piece": "In fast games, play safe moves first and quick moves second.",
             "allowed_mate": "Back rank! Give your king a little window before the clock gets low.",
             "missed_mate": "Mating patterns repeat: learn ten and you'll see them in one second.",
             "missed_material": "Two-move tricks win blitz games. Scan for forks and pins first.",
             "positional": "When the clock is short, a solid move beats a perfect one.",
             "default": "Spot the pattern in one second, check it in two."}, "#B85C38", "♘"),
    Persona("maestro-vale", "Maestro Vale", "Positional understanding: piece quality", ("positional", "middlegame"),
            ("Elegance first.", "Mind your pieces.", "A quiet moment matters."),
            {"hung_piece": "A beautiful piece is a protected piece. Grace needs a guard.",
             "allowed_mate": "Harmony around the king comes before any adventure.",
             "missed_mate": "Even elegance bows to a forced mate. Look for it.",
             "missed_material": "Material is the reward for better pieces. Collect it.",
             "positional": "Put every piece on its best square before you strike.",
             "default": "Improve your worst piece; the position will thank you."}, "#7A5C8A", "♝"),
    Persona("nora-bright", "Nora Bright", "Fundamentals: development and king safety", ("opening", "allowed_mate", "hung_piece"),
            ("Back to basics!", "You've got this.", "Let's fix the foundations."),
            {"hung_piece": "Basics: every piece you move should still be protected after it lands.",
             "allowed_mate": "Castle early, keep the pawns in front of your king, and you're safe.",
             "missed_mate": "When your opponent hasn't castled, look for checks on their king.",
             "missed_material": "Basics again: if it's free and safe, take it.",
             "positional": "Develop a new piece each move in the opening; no piece twice.",
             "default": "Develop, castle, connect the rooks, then attack."}, "#3E8A7A", "♙"),
    Persona("quinn", "Quinn", "Precision and opening principles", ("opening", "positional"),
            ("Precisely.", "Exactness matters.", "Be accurate."),
            {"hung_piece": "Precision means checking every square you leave undefended. No exceptions.",
             "allowed_mate": "One imprecise move near the king is one too many.",
             "missed_mate": "The precise move was a forced mate. Calculate checks first.",
             "missed_material": "Exact play converts: the capture was correct.",
             "positional": "Follow the principles: centre, development, king safety.",
             "default": "In the opening: centre, development, king safety. No exceptions."}, "#2F3A4A", "♖"),
    Persona("lian", "Lian", "Quiet positional play and prophylaxis", ("positional", "endgame"),
            ("Patience.", "Gently now.", "Calm down and breathe."),
            {"hung_piece": "Before moving, gently ask where each of your pieces is protected.",
             "allowed_mate": "Prophylaxis starts with the king: deny the opponent's best check.",
             "missed_mate": "Calm eyes see mates: look at the king's empty squares.",
             "missed_material": "Patience pays: the free material was there to collect.",
             "positional": "Ask what your opponent wants, and stop it first.",
             "default": "Slow down. A quiet move that stops their plan is often the best one."}, "#8A8F5A", "♕"),
    Persona("jo-spark", "Jo Spark", "Dynamic, unbalanced positions", ("missed_material", "middlegame"),
            ("Now it gets fun!", "Chaos is a ladder.", "Spicy!"),
            {"hung_piece": "Chaos is fun, but not when you donate pieces. Keep them tied together.",
             "allowed_mate": "Imbalance is great until your king is the imbalance.",
             "missed_mate": "In wild positions the fastest way out is mate. Look for it!",
             "missed_material": "Unbalanced positions hide free pieces: grab them.",
             "positional": "Imbalances are chances: play for them.",
             "default": "Make the position messy only when your pieces are ready for it."}, "#C2457A", "♞"),
    Persona("mira-calc", "Mira Calc", "Calculation and preparation", ("missed_mate", "missed_material", "positional"),
            ("Let's calculate.", "Count it out.", "Line by line."),
            {"hung_piece": "Count it: attackers versus defenders. If the numbers don't add up, don't go there.",
             "allowed_mate": "Calculate their forcing replies before yours; mate threats come first.",
             "missed_mate": "Calculate forcing lines to the end: this one ended in mate.",
             "missed_material": "Two moves deep the material was yours. Calculate one move further.",
             "positional": "When nothing forcing works, prepare: improve, then calculate again.",
             "default": "Calculate forcing lines to the end before you decide."}, "#4A4A8A", "♚"),
)


def by_id(persona_id: str) -> Persona:
    return next(p for p in PERSONAS if p.id == persona_id)
