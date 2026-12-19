# 🤝 Contributions

Who built what in the Virtual Keyboard project, based on the repository's
commits and pull requests.

| Contributor | GitHub | Main areas |
|---|---|---|
| **Ahmed Safwat** | [@aselsherif](https://github.com/aselsherif) | Keyboard, PINCH and DWELL modes, Arabic integration, interface, gestures, web app, architecture |
| **Judy Mohamed** | [@judy26-debug](https://github.com/judy26-debug) | DEPTH mode, hand size and distance, performance metrics, usability, first Arabic layout |

## Ahmed Safwat

- **Keyboard foundation:** the first working keyboard with hand interaction,
  `SPACE`, `BKSP`, `CLEAR` and `CAPS`, and the project setup with `uv`.
- **Typing modes:** PINCH and DWELL, with a key to switch between them
  ([#1]).
- **Layout and Arabic:** the reorganized layout, numpad, quit dialog and
  pressed-key effect. Brought the Arabic layout into the main app, with
  right-aligned text ([#2]).
- **Interface:** settings window, icon buttons, see-through key panel, metrics
  bar, and a keyboard that stays hidden until needed ([#8]).
- **Gestures and text cursor:** two open palms show the keyboard ([#8]),
  a thumb up confirms a window or hides the keyboard, and pointing with the index
  finger moves the text cursor ([#9]).
- **Web app:** the first Streamlit version over WebRTC ([#3]), then the current
  one, which runs entirely in the user's browser with MediaPipe JS and Pyodide
  ([#9]).
- **Architecture and docs:** one shared pipeline for both apps ([#3]), a single
  `app.py` entry point ([#9]), the architecture, frame flow and metrics guides
  ([#9]), and the README ([#10]).

## Judy Mohamed

- **Arabic keyboard:** the first Arabic layout and the on-screen language key,
  on the `feat/arabic-keyboard` branch. [#2] brought the layout into the main
  app.
- **Hand size:** the pinch is measured relative to the size of the hand, so it
  works for different hands and distances ([#4]).
- **Hand distance:** the "Move closer / Move back" hints, based on palm width
  ([#4]).
- **Performance metrics:** FPS and processing time, on screen and in a log file
  ([#5]).
- **Usability:** the `SHIFT` and `ENTER` keys, copying the typed text, and the
  "No hand detected" and "Low lighting" warnings ([#6]).
- **DEPTH mode:** pressing a key by moving the finger toward the camera ([#7]).
- **Tests:** unit tests for each of the features in [#4] to [#7].

## Pull requests

| PR | Author | What it added |
|---|---|---|
| [#1] | @aselsherif | DWELL and PINCH modes |
| [#2] | @aselsherif | New layout, numpad, quit dialog, Arabic keyboard |
| [#3] | @aselsherif | First Streamlit web version |
| [#4] | @judy26-debug | Pinch relative to hand size, distance hints |
| [#5] | @judy26-debug | FPS and processing time metrics |
| [#6] | @judy26-debug | Keyboard usability improvements |
| [#7] | @judy26-debug | DEPTH mode |
| [#8] | @aselsherif | Settings, icon buttons, show/hide, hand gestures |
| [#9] | @aselsherif | Web app in the browser, one entry point for both apps |
| [#10] | @aselsherif | Shorter README with the live app link |

[#1]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/1
[#2]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/2
[#3]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/3
[#4]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/4
[#5]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/5
[#6]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/6
[#7]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/7
[#8]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/8
[#9]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/9
[#10]: https://github.com/aselsherif/virtual-keyboard-on-screen/pull/10
