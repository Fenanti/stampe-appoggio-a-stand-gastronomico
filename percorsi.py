"""Percorsi dei file di lavoro del demone (log, config, sagra.ini) e delle risorse."""
import sys
from pathlib import Path

# In un exe --onefile __file__ punta alla cartella temporanea di estrazione:
# la base reale deve essere la cartella dell'eseguibile, non quella temp.
if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

# Le risorse impacchettate (--add-data) vivono in _MEIPASS quando siamo frozen.
RESOURCE_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))
ICON_FILE = RESOURCE_DIR / "favicon.ico"

SAGRA_DIR = Path(r"C:\sagra") if Path(r"C:\sagra").is_dir() else BASE_DIR
LOG_FILE = SAGRA_DIR / "talloncini_daemon.log"
CONFIG_FILE = SAGRA_DIR / "talloncini_daemon.ini"
SAGRA_INI = SAGRA_DIR / "sagra.ini"