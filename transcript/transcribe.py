import whisper

model = whisper.load_model("base")
result = model.transcribe("0802.MP3")

with open("transcript.txt", "w") as f:
    f.write(result["text"])

print(result["text"])

