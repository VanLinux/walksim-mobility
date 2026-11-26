"""La familia de Computer Modern distribuida con WalkSim, también en las figuras."""

from functools import lru_cache, wraps
from pathlib import Path

from matplotlib import font_manager, rc_context


@lru_cache(maxsize=1)
def _font_family():
    fonts = Path(__file__).resolve().parents[1] / "assets" / "fonts"
    regular = fonts / "lmroman10-regular.otf"
    if not regular.is_file():
        return "DejaVu Serif"
    for path in sorted(fonts.glob("*.otf")):
        font_manager.fontManager.addfont(str(path))
    return font_manager.FontProperties(fname=regular).get_name()


def use_plot_font(draw):
    @wraps(draw)
    def styled(*args, **kwargs):
        settings = {"font.family": [_font_family(), "DejaVu Serif"], "mathtext.fontset": "cm"}
        with rc_context(settings):
            return draw(*args, **kwargs)

    return styled
