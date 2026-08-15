"""textutil — module with a unittest-style suite (fallback fixture)."""


def shout(s):
    return s.upper() + "!"


def initials(name):
    return "".join(w[0].upper() for w in name.split() if w)


def squeeze(s):
    return " ".join(s.split())
