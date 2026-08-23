from src.config import HOLE_ROWS, HOLE_COLS, GRID_LEFT, GRID_TOP, GRID_COL_GAP, GRID_ROW_GAP


class Hole:
    def __init__(self, index: int, x: int, y: int):
        self.index = index
        self.x     = x       # centre x in screen coords
        self.y     = y       # centre y in screen coords
        self.mole  = None    # reference to Mole occupying this hole (or None)

    @property
    def occupied(self) -> bool:
        return self.mole is not None


def build_holes() -> list:
    """
    Create the 9 holes in a 3×3 grid and return them as a list.

    The grid lives in the RIGHT portion of the screen (x > GRID_LEFT).
    Layout is centred so it looks balanced even with the camera feed on the left.
    """
    holes = []
    idx = 0
    for row in range(HOLE_ROWS):
        for col in range(HOLE_COLS):
            x = GRID_LEFT + col * GRID_COL_GAP
            y = GRID_TOP  + row * GRID_ROW_GAP
            holes.append(Hole(idx, x, y))
            idx += 1
    return holes
