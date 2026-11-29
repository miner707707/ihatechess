# Piece sets

All sets come from the Lichess project (github.com/lichess-org/lila, `public/piece/`),
which records each set's author and licence in its COPYING.md. Only sets whose
licence allows inclusion in this GPLv3 program are bundled.
Each set's folder holds its licence text in `LICENSE` (the SVGs are unmodified copies).

| Folder | Name in Settings | Author | Licence |
|---|---|---|---|
| celtic | Celtic (default) | Maurizio Monge (github.com/maurimo/chess-art) | MIT |
| cburnett | Classic | Colin M.L. Burnett | GPLv2+ |
| merida | Merida | Armando Hernandez Marroquin | GPLv2+ |
| papercut | Papercut | Nikolay Anzarov (nikoichu.itch.io) | CC BY 4.0 |
| chessnut | Chessnut | Alexis Luengas (github.com/LexLuengas/chessnut-pieces) | Apache 2.0 |
| fantasy | Fantasy | Maurizio Monge | MIT |
| spatial | Spatial | Maurizio Monge | MIT |
| rhosgfx | Wood | RhosGFX (rhosgfx.itch.io) | CC0 1.0 |
| mpchess | Modern | Maxime Chupin (github.com/chupinmaxime) | GPLv3+ |
| totoy | Totoy | Kosal Sen | CC BY 4.0 |

To add your own set: create `assets/pieces/<name>/` with 12 files named
`wK wQ wR wB wN wP bK bQ bR bB bN bP` (`.svg` preferred, `.png` also works) and
add a row to `PIECE_SETS` in `src/chessvision/ui/pieces.py`.
