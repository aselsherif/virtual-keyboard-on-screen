# Hand-size pinch testing

This short protocol checks that the hand-size-relative pinch threshold works for
different people and distances. The pinch value shown in the app is
`thumb-index distance / hand size` (wrist to middle-finger knuckle).

## Steps

1. Start the app (`python src/main.py`) or the web version and confirm the overlay shows `Pinch: ... / 0.17`.
2. For each person, stand at a comfortable distance (about arm's length) and note the hand size/distance context.
3. Hold an open hand over the keyboard for a few seconds and record the typical open-hand pinch ratio shown.
4. Pinch thumb and index finger (as if pressing a key) and record the typical pinching ratio shown.
5. Type the same short sentence 3 times at the comfortable distance (for example: `hello world`). Record any false pinches or missed pinches.
6. Repeat step 5 at a second distance (closer or farther). Record the ratios and any false/missed pinches.

## Results

| Person | Hand size (px/context) | Distance from camera | Pinch ratio when pinching | Pinch ratio when open | False pinches | Missed pinches |
|---|---|---|---|---:|---:|---:|
| Small hand |  |  |  |  |  |  |
| Medium hand |  |  |  |  |  |  |
| Large hand |  |  |  |  |  |  |

Notes:
- "False pinches" = a key press happened while the hand was open/not pinching.
- "Missed pinches" = a deliberate pinch did not trigger a key press.
