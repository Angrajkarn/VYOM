# Measuring responsiveness

## VYOM component checks

Run `python -m benchmarks.local` from the root for the deterministic text workload. On a Mac, change to apps/mac and run `swift run -c release Measure` for the native command path. The latter measures decoding a click command and matching its label against 100 recognized text entries. Each iteration must match the expected rectangle. The runner alternates a linear scan and an indexed lookup on an unchanged screen. Index construction is excluded. These are component timings. Neither test measures speech, a live screen, application dispatch or another product.

## End-to-end comparison protocol

Use a single Mac with access to both tools. Record hardware, macOS version, tool versions, power mode, network, display scaling, and speed and approval settings in a run manifest. Use only synthetic data in a disposable app. Keep the same primary display, frontmost window, content and input method. Report default and high speed settings separately. Keep all confirmations enabled and include their time.

1. Prepare fixed fixtures. For example, click a unique “Next item” button that increments a visible counter, type a fixed sentence into a blank plain text document, or highlight a unique heading. Verify the counter increment, exact saved text, or correct rectangle. Never use a real transaction.
2. Capture a timestamped recording including the input and the entire target. Start typed timing on submission. Start voice timing at the end of the spoken command and separately note actions that began during speech. Stop on the first frame showing the verified outcome. Report acquisition and measurement resolution. Count wrong targets, missing effects and timeouts as failures. Use a predefined 30 second timeout.
3. Run at least 30 paired trials per task and mode after separate warmups. Alternate the order by pair. Restore the fixture between attempts. Keep failed trials in the CSV. Record intervention counts and startup times in the run manifest.
4. Copy mac-pairs.csv and enter a row per attempt. Use the same machine, mode, task and trial ID for both systems, system labels VYOM and Skydive, positive elapsed milliseconds and verified values yes or no. Run `python -m benchmarks.paired path/to/results.csv`. The script rejects missing pairs, duplicates and invalid timings. It reports success counts across all attempts, plus median and nearest-rank p95 for pairs both systems completed. A ratio above one favors VYOM on the matched median only.

Publish raw measurements, failure cases and uncertainty before making any comparative performance claim. The empty template contains no competitor results.
