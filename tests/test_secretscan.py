"""Layer 4 (secret scan) — patterns assembled at runtime so this repo never
contains a credential-shaped literal (GitHub push protection would also
object to committed fixtures)."""
import os

from buildgate import secretscan
from buildgate.secretscan import SECRET_RE


def _fake(kind: str) -> str:
    return {
        "ghp": "ghp_" + "A1b2" * 6,
        "gho": "gho_" + "A1b2" * 6,
        "fine_grained": "github_pat_" + "x" * 24,
        "sk": "sk-" + "a1B2" * 8,
        "aws": "AKIA" + "ABCDEFGH12345678",
        # split so neither this source file nor push-protection scanners see
        # an assembled PEM header literal
        "pem": "-----BEGIN RSA " + "PRIVATE" + " KEY-----",
        "slack": "xoxb-" + "1234567890-abc",
        "google": "AIza" + "Sy" + "c" * 30,
    }[kind]


def test_each_pattern_detected(tmp_path):
    for kind in ("ghp", "gho", "fine_grained", "sk", "aws", "pem", "slack",
                 "google"):
        assert SECRET_RE.search(_fake(kind)), kind


def test_hit_reported_with_relpath(tmp_path):
    d = tmp_path / "p"
    (d / "sub").mkdir(parents=True)
    (d / "sub" / "settings.py").write_text(f"KEY = '{_fake('sk')}'\n")
    res = secretscan(str(d))
    assert not res.ok
    assert res.hits == [os.path.join("sub", "settings.py")]


def test_clean_project(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "lib.py").write_text("API = 'configure me at runtime'\n")
    res = secretscan(str(d))
    assert res.ok
    assert res.hits == []


def test_git_dir_ignored(tmp_path):
    d = tmp_path / "p"
    (d / ".git").mkdir(parents=True)
    (d / ".git" / "config").write_text(f"url = https://{_fake('ghp')}@x\n")
    (d / "lib.py").write_text("X = 1\n")
    assert secretscan(str(d)).ok


def test_binaryish_file_no_crash(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "blob.bin").write_bytes(bytes(range(256)) * 4)
    (d / "lib.py").write_text("X = 1\n")
    assert secretscan(str(d)).ok


def test_prose_not_flagged():
    for s in ("the ghp_ prefix marks classic tokens",  # prefix, no body
              "ask nicely",                            # 'sk-' needs 30+ chars
              "AKIA is an AWS prefix",                 # needs 16 uppercase/digits
              "risk-averse people"):
        assert not SECRET_RE.search(s), s


def test_result_to_dict(tmp_path):
    d = tmp_path / "p"
    d.mkdir()
    (d / "a.txt").write_text("clean\n")
    assert secretscan(str(d)).to_dict() == {"ok": True, "hits": []}
