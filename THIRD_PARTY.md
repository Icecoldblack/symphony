# Credits

Symphony is built on other people's open source work. None of it is copied into this repo. The
installer downloads each piece from its own home, and each one keeps its own license.

| Project | What Symphony uses it for | License |
| --- | --- | --- |
| [OpenJarvis](https://github.com/open-jarvis/OpenJarvis) | Connection to the language model, web search tool, secret scanning | Apache 2.0 |
| [Ollama](https://github.com/ollama/ollama) | Runs the language model on the laptop | MIT |
| [Qwen 3.5 4B](https://ollama.com/library/qwen3.5) | The language model | See its page |
| [openWakeWord](https://github.com/dscripka/openWakeWord) and [pyopen-wakeword](https://github.com/rhasspy/pyopen-wakeword) | Turning sound into features for the wake word model | Apache 2.0 for the code |
| [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with OpenAI's Whisper `base.en` | Speech to text | MIT |
| [Piper](https://github.com/OHF-Voice/piper1-gpl) | Text to speech | GPL 3.0 |
| [Jenny (Dioco)](https://github.com/dioco-group/jenny-tts-dataset) | Symphony's voice | Commercial use allowed, credit required |
| [sherpa-onnx](https://github.com/k2-fsa/sherpa-onnx) | Runs the two voice ID models | Apache 2.0 |
| [3D-Speaker](https://github.com/modelscope/3D-Speaker) CAM++ | Voice ID model 1 | See its page |
| [WeSpeaker](https://github.com/wenet-e2e/wespeaker) ResNet34 | Voice ID model 2 | See its page |
| [LibriTTS-R](https://www.openslr.org/141/) voices for Piper | Practice voices for training the wake word | See its page |
| [Open-Meteo](https://open-meteo.com) | Weather | CC BY 4.0 for the data |
| [ddgs](https://github.com/deedy5/ddgs) | Finding YouTube videos | MIT |
| [icalendar](https://github.com/collective/icalendar) | Reading the calendar file | BSD 2 Clause |
| [recurring-ical-events](https://github.com/niccokunzmann/python-recurring-ical-events) | Working out repeating events | LGPL 3.0 or later |
| [21st.dev](https://21st.dev) | Design ideas for the popup. No code was copied. | |

Symphony's own code is under the MIT license. Piper is under the GPL, so anyone who ships a package
with Piper inside it has to follow the GPL for that package.

Spotify, YouTube and Windows belong to their owners. Symphony is not connected to or approved by them.
