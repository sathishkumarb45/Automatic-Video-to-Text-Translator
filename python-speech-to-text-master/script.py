import tkinter as tk
from tkinter import filedialog, messagebox
import speech_recognition as sr
from langdetect import detect
from pydub import AudioSegment
from pydub.effects import low_pass_filter, high_pass_filter
import numpy as np
import os
from scipy.io.wavfile import read, write
from spellchecker import SpellChecker
from noisereduce import reduce_noise
from moviepy.editor import VideoFileClip, AudioFileClip
from googletrans import Translator


def remove_noise_from_audio(audio_file_path):
    """Remove noise and music from the audio file."""
    try:
        # Load the audio file
        rate, data = read(audio_file_path)

        # Process the audio in chunks to avoid memory issues
        chunk_size = int(rate * 10)  # Process in 10-second chunks
        reduced_audio = np.array([], dtype=np.int16)

        for start in range(0, len(data), chunk_size):
            end = start + chunk_size
            chunk = data[start:end]

            # Reduce noise for the chunk
            reduced_chunk = reduce_noise(y=chunk, sr=rate)
            reduced_audio = np.concatenate((reduced_audio, reduced_chunk))

        # Save noise-reduced audio
        noise_reduced_path = "noise_reduced_audio.wav"
        write(noise_reduced_path, rate, reduced_audio.astype(np.int16))

        # Apply low-pass and high-pass filters
        audio_segment = AudioSegment.from_wav(noise_reduced_path)
        filtered_audio = low_pass_filter(audio_segment, cutoff=3000)  # Remove high frequencies
        filtered_audio = high_pass_filter(filtered_audio, cutoff=100)  # Remove very low frequencies

        final_audio_path = "cleaned_audio.wav"
        filtered_audio.export(final_audio_path, format="wav")
        return final_audio_path
    except Exception as e:
        print(f"Error during noise removal: {e}")
        return audio_file_path


def create_subtitles_from_video(video_file, output_srt, target_language='ta'):
    """Generate subtitles from video with translations."""
    try:
        video = VideoFileClip(video_file)
        audio = video.audio
        audio_file = "extracted_audio.wav"

        # Save audio as a .wav file
        audio.write_audiofile(audio_file)

        # Remove noise from audio
        audio_file = remove_noise_from_audio(audio_file)

        recognizer = sr.Recognizer()
        subtitles = []
        segment_duration = 10  # Duration of each audio chunk in seconds

        total_duration = int(audio.duration)
        for start_time in range(0, total_duration, segment_duration):
            end_time = min(start_time + segment_duration, total_duration)
            audio_chunk = audio.subclip(start_time, end_time)

            temp_audio_file = f"chunk_{start_time}_{end_time}.wav"
            audio_chunk.write_audiofile(temp_audio_file)

            with sr.AudioFile(temp_audio_file) as source:
                audio_data = recognizer.record(source)
                text, detected_language = process_audio(audio_data, recognizer)

                if text:
                    translated_text = translate_text(text, target_language=target_language)
                    start_time_str = format_time(start_time)
                    end_time_str = format_time(end_time)
                    subtitle = f"{len(subtitles) + 1}\n{start_time_str} --> {end_time_str}\n{text} ({translated_text})\n"
                    subtitles.append(subtitle)

            os.remove(temp_audio_file)

        with open(output_srt, "w", encoding="utf-8") as f:
            f.writelines(subtitles)

        print(f"Subtitles saved to {output_srt}")
    except Exception as e:
        print(f"Error generating subtitles: {e}")


def process_audio(audio, recognizer):
    """Convert speech to text using Google Web Speech API."""
    try:
        text = recognizer.recognize_google(audio)
        print("You said: " + text)

        # Detect the language of the text
        language = detect_language(text)

        # Map detected language codes to readable language names
        language_map = {
            "ta": "Tamil",
            "en": "English",
            "hi": "Hindi",
            "ml": "Malayalam",
            "te": "Telugu",
        }
        detected_language = language_map.get(language, "Unknown Language")
        return text, detected_language
    except sr.UnknownValueError:
        return "Could not understand the audio.", "Unknown"
    except sr.RequestError as e:
        return f"Recognition service error: {e}", "Unknown"
    except Exception as e:
        return f"An error occurred: {e}", "Unknown"


def detect_language(text):
    """Detect the language of the transcribed text."""
    try:
        language = detect(text)
        return language
    except Exception as e:
        print(f"Error detecting language: {e}")
        return None


def translate_text(text, target_language='ta'):
    """Translate text using Google Translate API."""
    try:
        translator = Translator()
        translated = translator.translate(text, dest=target_language)
        return translated.text
    except Exception as e:
        print(f"Translation Error: {e}")
        return "Translation failed."


def format_time(seconds):
    """Format time in SRT format (HH:MM:SS,MMM)."""
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    milliseconds = int((seconds - int(seconds)) * 1000)
    return f"{hours:02}:{minutes:02}:{int(seconds):02},{milliseconds:03}"


def video_to_text():
    video_file = filedialog.askopenfilename(filetypes=[("Video Files", "*.mp4 *.mov *.avi *.flv *.mkv")])
    if not video_file:
        return

    output_srt = "output_subtitles.srt"
    target_language = 'ta'  # Target language code for translation (e.g., 'ta' for Tamil)
    create_subtitles_from_video(video_file, output_srt, target_language)
    messagebox.showinfo("Info", f"Subtitles generated and saved to {output_srt}")


def speech_to_text():
    """Convert speech from microphone to text."""
    recognizer = sr.Recognizer()
    with sr.Microphone() as source:
        print("Speak something...")
        try:
            audio = recognizer.listen(source)
            text, detected_language = process_audio(audio, recognizer)
            print(f"Transcribed Text: {text}\nDetected Language: {detected_language}")
            messagebox.showinfo("Speech to Text", f"Transcribed Text: {text}\nDetected Language: {detected_language}")
        except Exception as e:
            print(f"Error: {e}")
            messagebox.showerror("Error", "An error occurred during speech recognition.")


def external_audio_to_text():
    """Process an external audio file, convert to text, and translate."""
    # Prompt user to select an audio file
    audio_file = filedialog.askopenfilename(filetypes=[("Audio Files", "*.mp3 *.wav *.flac *.m4a *.ogg")])
    if not audio_file:
        return

    # Convert audio to WAV if necessary
    audio_file = convert_to_wav(audio_file)

    # Process audio and convert to text
    recognizer = sr.Recognizer()
    with sr.AudioFile(audio_file) as source:
        audio_data = recognizer.record(source)
        text, detected_language = process_audio(audio_data, recognizer)

    # If transcription is successful, translate text
    if text:
        target_language = 'ta'  # Example target language (Tamil)
        translated_text = translate_text(text, target_language)

        print(f"Original Text: {text}")
        print(f"Translated Text: {translated_text}")

        messagebox.showinfo("Text Transcription & Translation",
                            f"Original Text: {text}\n\nTranslated Text: {translated_text}")
    else:
        messagebox.showerror("Error", "Failed to transcribe audio.")


def convert_to_wav(audio_file_path):
    """Convert audio file to WAV format."""
    audio = AudioSegment.from_file(audio_file_path)
    wav_file_path = "converted_audio.wav"
    audio.export(wav_file_path, format="wav")
    return wav_file_path


# GUI Setup
root = tk.Tk()
root.title("Audio to Text & Translation")

# Buttons for each functionality
video_button = tk.Button(root, text="Generate Subtitles from Video", command=video_to_text)
speech_button = tk.Button(root, text="Speech to Text", command=speech_to_text)
audio_button = tk.Button(root, text="Translate External Audio to Text", command=external_audio_to_text)

# Layout the buttons
video_button.pack(pady=10)
speech_button.pack(pady=10)
audio_button.pack(pady=10)

root.mainloop()
