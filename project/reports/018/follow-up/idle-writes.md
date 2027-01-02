# Writes lost when an idle MySQL connection dies

Found in a review of ticket 18. Base `8fa75b14`, MySQL 8.0, disposable server from `project/character_faults.py`.

## Problem

Ticket 18 stopped the MySQL driver from replaying a write with an unknown outcome. MySQL reports error 2013 for a
write that was in flight, and also for one sent on a connection that had already died. The second kind was never
received, but it was dropped too. In a probe with connections killed between writes, MySQL saved 0 of 3 writes and
the PostgreSQL driver saved 3 of 3.

## Change

`MySQLEngine::EnsureConnected` polls the socket before a statement is sent. It costs one system call without waiting.
If the server has closed the connection, the driver reconnects and then sends the write for the first time. A
transaction does the same check before COMMIT. Because COMMIT was not sent, the whole transaction can run again.

The no-replay rule did not change. If the connection is lost after the send, the outcome is unknown, the write is not
repeated and the log says so. There is still a small window between the check and the send. A connection that dies in
it is treated as in flight, which can lose the write but never runs it twice.

## Results

`idle_losses` in `project/character_faults.py`. Each write is counted in the table afterwards.

| Case | Raw | Prepared | Transaction |
| --- | --- | --- | --- |
| Connection killed between writes | 3 of 3 | 3 of 3 | 3 of 3 |
| MySQL stopped for 2 s and started | 1 of 1 | 1 of 1 | 1 of 1 |

After a keepalive that failed, both pooled connections write in turn. The one that reconnects first can get the
socket number that the other one remembers, so the check also looks at whether the client library still has a socket.

| Writes after a failed keepalive | Before this check | Now |
| --- | --- | --- |
| Raw | 5 of 6 | 6 of 6 |
| Prepared | 5 of 6 | 6 of 6 |
| Transaction | 6 of 6 | 6 of 6 |

No write ran twice and none was logged as unknown.

The existing in-flight cases in `faults` are still safe: `disconnect`, `exhaust`, `commit.absent`, `commit.durable`,
`write.absent` and `write.durable`.

## Self-review

Claude Opus 5.6, against `.agents/docs/code-review.md`.

- A TLS session ticket also makes the socket readable. `mysql_ping` tells it apart from a close.
- An unread result makes the ping fail with "commands out of sync". That is not a lost connection, so the statement
  runs and reports its own error.
- If the connection is lost inside an open transaction, the statement fails and the transaction starts again.
- The Windows branch uses `WSAPoll`. It was not compiled.
- The second commit restores the query text and the server's error in the log of a failed write. Ticket 18 had
  reduced both to a number.
