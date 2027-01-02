# Live rejection and recovery

Tested only a fresh MySQL trial on the Playerbots WotLK 3.3.5a pair. The trade and initial refusal used core `74316cc7b` and module `c420803d`. The repeat used the same trial and the rebuilt worldserver with core fix `77b2757d9`. No default realm tables participated. These scenarios use the existing live clients with temporary constraints in the disposable character schema. The success-oriented Go test must fail during the negative phase. Its exit code alone is insufficient evidence.

## Two-party trade

With zero random bots and no characters in the trial, a temporary check on the character money column excluded the proposed 45,000 copper balance. Ran `TestTrade_ItemGoldDualAcceptInventories`. MySQL rejected statement 383 with error 3819. The clients timed out waiting for completion, both reporting false. After logout both online markers were zero.

| Observation | Sender copper | Receiver copper | Sender linen | Receiver linen |
| --- | ---: | ---: | ---: | ---: |
| Offered | 50,000 | 10,000 | 1 | 0 |
| Rejected and logged out | 50,000 | 10,000 | 1 | 0 |
| Restarted | 50,000 | 10,000 | 1 | 0 |
| Successful control with a fresh pair | 45,000 | 15,000 | 0 | 1 |

There was one linen item instance, with count one. The sorted character, balance, online, inventory, item owner and stack count rows matched byte-for-byte before shutdown, after shutdown and after restart. Removed the test constraint before restart. Login, same-character relog and the positive trade passed. The control used new harness characters.

## Rejected login

A temporary check required the online field to stay zero. The first run reproduced a worldserver assertion in the unit destructor after MySQL rejected statement 255. The fully loaded character still had active auras and the account stayed online. Follow-up login attempts could not connect. The server now cleans up loaded state before detaching and deleting the character.

Repeated `TestSmoke_ValidLoginEnterWorld` with the check active. All three attempts hit database error 3819 without receiving world verification. The server stayed up. No character or account remained online. Removed the constraint and ran the login and relog tests on the same process. Both passed, then both processes shut down cleanly.

## Repeating the checks

Use `project/stack.sh start 0 --benchmark --fresh`. Verify the resulting trial is disposable and empty before applying the trade constraint. Point the existing harness at the trial's auth and characters databases. Collect the failure, logout and persistence evidence above. Remove the trial constraint between phases. Use the same stopped trial for restart through `stack.start(..., benchmark=True, restored=trial)`. Run the login refusal separately. From the core root the existing harness selections are

```sh
(cd e2e && go test -tags=e2e -count=1 -parallel=1 -run '^TestTrade_ItemGoldDualAcceptInventories$' ./suites/social/trade)
(cd e2e && go test -tags=e2e -count=1 -parallel=1 -run '^TestSmoke_ValidLoginEnterWorld$' ./smoke)
(cd e2e && go test -tags=e2e -count=1 -parallel=1 -run '^TestSmoke_RelogSameCharacterWorldAlive$' ./smoke)
```

Trade refusal requires a fresh session to discard speculative inventory. These checks do not directly test a live auction buyout, guild item merge, COD delivery, or an external writer in the interval between two database pools.
