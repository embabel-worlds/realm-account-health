"""Mutation: every …ForAccount view answers as it did before an argument that is no account key was told apart,
so a display name reads as "not a customer" again. verify_accuracy.py must go red on each of the five views.
  python3 tests/accuracy/mutate_account_key.py <realm dir>"""
import re, sys

D = sys.argv[1]


def edit(f, pattern, to, n):
    t = open(D + f).read()
    t, k = re.subn(pattern, to, t, flags=re.S)
    assert k == n, (f, pattern, k)
    open(D + f, "w").write(t)


# receivables, recurring and pipeline: the shape and unknown-key branches go, the old first branch is the answer again
edit("/views/health.yml", r"CASE WHEN NOT shaped THEN [^\n]*\n\s+WHEN a\.name IS NULL THEN 'UNKNOWN ACCOUNT KEY[^\n]*\n\s+WHEN ", "CASE WHEN ", 3)
# cases: the two branches in front of the old empty answer
edit("/views/health.yml", r"\n\s+WHEN NOT shaped THEN [^\n]*\n\s+WHEN a\.name IS NULL THEN 'UNKNOWN ACCOUNT KEY[^\n]*", "", 1)
edit("/views/conclusions.yml", r"\n\s+WHEN NOT shaped THEN [^\n]*\n\s+WHEN k\.name IS NULL THEN 'UNKNOWN ACCOUNT KEY[^\n]*", "", 1)
