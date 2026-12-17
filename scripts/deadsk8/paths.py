"""Where the neighbouring checkouts are: from the environment (scripts/build.sh sources config.sh), else from config.sh itself
(copy config.example.sh to config.sh and set ALTUI_DEV there). No default path: the tools never guess where another checkout lives."""
import os, subprocess

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def env(name):
    """The value of a config.sh variable: the environment first, then config.sh in this repo; stops when neither has it."""
    v = os.environ.get(name)
    cfg = os.path.join(W, "config.sh")
    if not v and os.path.exists(cfg):
        v = subprocess.run(["bash", "-c", 'source "$1" >/dev/null 2>&1; printf "%s" "${!2}"', "_", cfg, name], capture_output=True,
                           text=True).stdout.strip()
    if not v: raise SystemExit("%s is not set: set it in config.sh (see config.example.sh)" % name)
    return v


def altui_dev(): return env("ALTUI_DEV")


def extracted():
    """Game extracts ($EXTRACTED from config.sh); without one, build/extracted in this repo."""
    try: return env("EXTRACTED")
    except SystemExit: return os.path.join(W, "build", "extracted")
