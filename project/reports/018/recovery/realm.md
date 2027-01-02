# MySQL realm checks on Playerbots WotLK 3.3.5a

## Client and recovery checks

The full C++ suite passed 6,608 tests, skipped 5,479 and disabled one. The workerless guild fixture originally stalled because withdrawals now wait for a commit. A test worker now completes that request on the successful paths. The five guild withdrawal cases passed. Repeating the suite with the stale coverage counter archived gave the same totals without profiling warnings.

On a fresh disposable realm the smoke target passed eight top-level cases and skipped 174. Six trade cases and three guild cases passed separately. The guild cases cover charter purchase, charter funds and multi-bot login. See [live rejection and restart evidence](live.md) for the trade and login failure tests, including the initial login crash. Auction and guild transfer rejections still rely on synthetic checks.

[Recreation](recreation.json) started with two random accounts and 20 characters. The deletion pass left zero of each. The next start recreated both accounts and 20 characters, with 20 online. Unrelated account, character, guild and asset checks matched at both boundaries.

Run the following on an isolated local test realm. Point the existing harness DSNs at the fresh trial before running the Go suites. Stop the realm before recreation.

```sh
(cd "$AC/build/src/test" && ./unit_tests --gtest_brief=1)
project/stack.sh start 0 --benchmark --fresh
make -C e2e e2e-smoke
(cd e2e && go test -tags=e2e -count=1 -timeout 30m -p 1 -parallel 1 -v ./suites/social/trade ./suites/guild/charter_bank)
project/stack.sh stop
python3 -B project/tests/character_realm.py recreation --output "$results/recreation.json"
```

## Matched world runs

Use the [pair runner](../../../tests/character_pair.py) from the candidate. Run its snapshot mode once in the reference checkout with an unused private directory. The first attempt stopped before measurement because the cleanly stopped trial was still in the live directory. Archiving it made it eligible for snapshot selection. The runner now performs that step. For each world run use the corresponding checkout and build, with the same snapshot directory.

```sh
python3 -B "$runner" snapshot "$reference_build" "$snapshot" "$results/unused.json"
# In each matching checkout, in order 16a, 18a, 18b, 16b
python3 -B "$runner" world "$build" "$snapshot" "$results/world-$arm.json"
```

The JSON files include source revisions, binary digests, restored database hashes, settings, samples and timing distributions. Candidate runtime code ends at `77b2757d9`. The next two commits changed only the unit fixture and benchmark runner. The same machine ran both revisions with direct collection, 30 seconds of warmup after population and 900 seconds of measurement. Each run had 91 samples of 50 online bots. Free play varies between runs. The [scripted comparison](comparison.md) measures throughput at matched offered load. Times below are microseconds.

| Run | World mean | World p95 / p99 | Character wait p95 / p99 | Queue p95 / p99 |
| --- | ---: | ---: | ---: | ---: |
| 16a | 29632.722 | 123139 / 224965 | 2467 / 2467 | 4676785 / 13907755 |
| 18a | 24385.143 | 99462 / 163282 | 2988 / 2988 | 433079 / 9904411 |
| 18b | 33718.787 | 139968 / 273501 | 939 / 939 | 2649815 / 17008520 |
| 16b | 41001.601 | 182111 / 399248 | 290 / 290 | 6256845 / 16898344 |

Neither pair flagged a world or synchronous wait tail increase over 20% and at least 1 ms. World p95 and p99 fell in both pairs. Synchronous wait p99 rose by 521 and 649 microseconds. Only 16, 9, 3 and 4 synchronous waits were recorded respectively, so those percentiles reflect individual maxima. Character queue p99 reached about 17 seconds on both revisions in the reverse pair. The scripted tests check drain behavior after submissions stop. Free play does not isolate an offered rate or a drain interval.

Log review found two missing creature waypoint messages in each reference run and the second candidate run, all under the SQL logging category. The first candidate logged none. There was no new database error type.

Raw runs are [16a](world-16a.json), [18a](world-18a.json), [18b](world-18b.json) and [16b](world-16b.json). The extra database error counts come from reviewing the error, auth and server logs before each subsequent start.
