"""Checks if a season is safe to use. The command that runs it is check.py.
make_java.py uses the part that checks the mode list.

It is plain Python with nothing to install, like the engine. Students don't edit it.
"""

from season_check.check import check_season, read_mode_list
from season_check.problem import Problem, show

__all__ = ["Problem", "check_season", "read_mode_list", "show"]
