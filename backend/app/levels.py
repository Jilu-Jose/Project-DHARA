NAMES = {0: "normal", 1: "watch", 2: "warning"}


def level_for(p: float, watch: float, warning: float) -> int:
    return 0 if p < watch else (1 if p < warning else 2)
