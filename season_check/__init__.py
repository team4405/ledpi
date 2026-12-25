"""Checks if a season is safe to use. The command that runs it is check.py.

It is plain Python with nothing to install, like the engine. Students don't edit it.
"""

from season_check.check import check_season
from season_check.problem import Problem

__all__ = ["Problem", "check_season"]
