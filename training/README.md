# Training the wake word

`app/wakeword.npz` is a small neural network that only knows one thing: does the last 1.3 seconds
sound like "Hey Symphony"? This folder makes one.

No one had to record anything. The practice audio comes from 904 computer voices. 780 are used for
training and the other 124 are only used for testing.

1. **`make_data.py`** says the wake phrase, 68 look alikes ("Hey sympathy", "Hey Stephanie") and
   normal sentences in random voices, speeds and pitches. It then adds echo, different microphones,
   noise, people talking and music.
2. **`train.py`** trains the network. It is plain NumPy, including the backward pass and Adam.
3. **`make_data.py --mine`** plays background sound to that first network and keeps the moments
   that fooled it. Training again with those removes most false alarms.
4. **`evaluate.py`** tests the result on the 124 voices it never heard.

## Run it

You need Linux, `pip install numpy onnxruntime piper-tts==1.9.2`, and Piper's `en_US-libritts_r-medium` voice:

```bash
python -m piper_tts.download_voices en_US-libritts_r-medium
python make_data.py --voice en_US-libritts_r-medium.onnx --minutes 20
python train.py
python make_data.py --voice en_US-libritts_r-medium.onnx --minutes 15 --mine wakeword.npz
python train.py
python evaluate.py
```

Then copy `wakeword.npz` into `app/`. For a different phrase, change `WAKE` and `LOOKALIKES` in
`sentences.py`.

The model in `app/` was made with an earlier, messier version of these scripts that followed the
same steps with more data. A new run will not give exactly the same numbers.
