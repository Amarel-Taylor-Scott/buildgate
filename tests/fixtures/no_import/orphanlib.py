"""orphanlib — module its tests never import (gamed fixture)."""


def slugify(s):
    return "-".join(s.lower().split())
