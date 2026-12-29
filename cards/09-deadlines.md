---
target: viour/deadlines.py
lang: python
test: tests/cards/test_deadlines.py
---
Timing of a helper processor (for example a second graphics chip) relative to the main one. All times in milliseconds.
`finish(input_ready, transfer_in, execute, transfer_out, sync, start=None)`: the work starts at max(input_ready, start) (at input_ready when start is None); returns the time at which the output can be used: start + transfer_in + execute + transfer_out + sync.
`latest_start(deadline, transfer_in, execute, transfer_out, sync)`: the latest start that still meets the deadline.
`classify(offset, frame_ms, input_kind)`: `offset` is the start relative to the start of the frame that uses the result. `input_kind` is 'current', 'previous', 'predicted' or 'independent'. Returns a dict {'legal': bool, 'stale_frames': int}:
- 'current': legal only when offset >= 0; stale_frames 0.
- 'previous': the input is the state of the last frame that had started at that time: legal always; stale_frames = 0 when offset >= 0, otherwise ceil(-offset / frame_ms).
- 'predicted': legal always, stale_frames 0. 'independent': legal always, stale_frames 0.
- another kind: ValueError.
`summary(rows)`: rows is a list of dicts with 'offset', 'frame_ms' (measured), 'missed' (bool). Returns a list sorted by offset with one dict for each offset: {'offset', 'n', 'median_ms' (statistics.median of frame_ms), 'missed' (share of missed rows, 0 to 1)}.
`best(summary_rows, max_missed=0.0)`: the dict with the smallest median_ms among those with missed <= max_missed; the smaller absolute offset wins a tie; None when there is none.
