# Demo: a check that fails, then passes

One real run of the quickstart commands, on a new repository with one staged file. The first file has a skipped test
and an empty catch; the second is the same file with both fixed. Output is copied as printed by agent-checks 0.1.6;
only the `exit` lines are added, to show the exit status.

$ agent-checks check --staged
agent-checks: 2 problems in the lines this change adds.

skip-test: You disabled a test. A skipped test hides the bug it was written to catch. Fix the code or the test so it passes; if the test is obsolete, delete it and say why in the commit.
  sample.py:3  | @pytest.mark.skip
  If this is deliberate, put `agent-checks: allow skip-test -- <why>` in a comment on this line or the one above.

empty-catch: This catch block swallows the exception, so the failure disappears without a trace. Handle it, log it with context and rethrow, or narrow the catch to the exception you expect. If dropping it is right, say why in a comment inside the block.
  sample.py:10  | except Exception:
  If this is deliberate, put `agent-checks: allow empty-catch -- <why>` in a comment on this line or the one above.

Fix each one at its cause, then run the same command again. Do not bypass the check (--no-verify, LEFTHOOK=0) or weaken the rule to get past it.
exit 1

$ agent-checks check --staged
agent-checks: ok (1 files, 6 added lines)
exit 0
