"""Opens the installed player: the shortcut runs  runtime\\pythonw.exe app\\start.py  (the official Python, signed by the Python Software Foundation).
There is no program of our own to trust blindly: the readable source of the player lies in this folder."""
import os
import runpy
import sys

here = os.path.dirname(os.path.abspath(__file__))
sys.frozen = True                      # an installed copy: the program files are here, the data is one folder up
sys._MEIPASS = here
sys.msch_home = os.path.dirname(here)
sys.msch_open = f'"{sys.executable}" "{os.path.abspath(__file__)}"'   # the command that opens the player
sys.argv[0] = os.path.join(here, "desktop.py")
runpy.run_path(sys.argv[0], run_name="__main__")
