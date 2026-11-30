# WorkerSaathi frontend

FastAPI serves this HTML, CSS, and JavaScript at `/voice`. Follow the [local setup](../README.md#run-locally) and use the backend URL so the browser and API share an origin.

- `index.html` defines the voice workspace, legal tools, and state guides.
- `css/07-workspace.css` holds the shared navigation, voice screen, and state guide styles.
- `js/voice.js` and `js/audio.js` manage push-to-talk input and reply playback. The recorder supports WebM and MP4 where the browser provides them.
- `js/state_guides.js` reads the public state knowledge endpoints without creating a case.

The key-free sample works through typed turns. For live voice input on another device, open the app’s HTTPS address and allow microphone access. When reply audio is available, **Read** plays it after a tap.
