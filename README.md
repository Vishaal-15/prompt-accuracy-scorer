Prompt Accuracy Scorer

A Streamlit app that scores how well a text prompt reproduces a reference image. You upload an original image and enter the prompt you think describes it. The app generates an image from your prompt with DALL·E 3, then asks GPT-4o to compare the generated image with your original and return a similarity score from 0 to 100 with a short reason. Scores are saved to a leaderboard.

How it works
Enter a name, upload a reference image (PNG/JPEG) and write a prompt.
The prompt is sent to DALL·E 3 (dall-e-3, 1024x1024) to generate an image.
Both images are sent to GPT-4o, which is asked to reply only in the format Score: <number> / Reason: <brief reason>.
The score is parsed, clamped to 0–100, shown to the user and appended to leaderboard.csv.
Security measures in the code
Area	What ap.py does
Secrets	The OpenAI API key is read from the OPENAI_API_KEY environment variable or Streamlit secrets. It is never hardcoded, and the app stops if it is missing.
File upload	Files over 5 MB are rejected. The MIME type must be image/png, image/jpeg or image/jpg. The file must also decode as a real image (Pillow), and it is converted to RGB and re-encoded as PNG before being sent to the API.
Input limits	Name is limited to 50 characters and prompt to 500, checked before any API call. Values are trimmed and truncated again before being saved.
Output handling	The model's reply is parsed with a regex. The score is clamped to 0–100 and defaults to 0 with a warning if it can't be parsed.
Network	The generated image URL must start with https://. The download has a 10-second timeout and checks the HTTP status.
Error handling	Users see generic error messages. Internal exceptions are not shown.
Known limitations

This is a small project, and it does not defend against everything. Planned improvements:

Prompt injection: the user's prompt is placed directly into the GPT-4o instruction text, and there is no filtering of instruction-like content in it.
Upload checks: the MIME type comes from the browser and is not verified server-side beyond decoding the image.
Leaderboard storage: names and prompts are written to a CSV without escaping, so values starting with =, +, - or @ could act as formulas if the file is opened in a spreadsheet. The file is also shared by all users and is not safe for concurrent writes.
No authentication or rate limiting: anyone with access to the app can trigger paid API calls.
No automated tests yet.
Tech stack

Python · Streamlit · OpenAI API (DALL·E 3, GPT-4o) · Pillow · pandas · requests

Getting started
Prerequisites
Python 3.10+
An OpenAI API key with access to dall-e-3 and gpt-4o
Install
bash
git clone https://github.com/Vishaal-15/prompt-accuracy-scorer.git
cd prompt-accuracy-scorer
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install streamlit openai pillow pandas requests
Configure the API key

Use an environment variable:

bash
export OPENAI_API_KEY="your_key_here"      # Windows PowerShell: $env:OPENAI_API_KEY="your_key_here"

or, for Streamlit, put it in .streamlit/secrets.toml (do not commit this file):

toml
OPENAI_API_KEY = "your_key_here"
Run
bash
streamlit run ap.py
Repository contents
File	Purpose
ap.py	The Streamlit app
leaderboard.csv	Saved scores (name, prompt, score)
original.jpg	Sample reference image for trying the app
Roadmap
 Allowlist-based validation of name and prompt text
 Prompt-injection hardening (treat user text strictly as data in the scoring request)
 Escape CSV-formula characters on save, or move the leaderboard to SQLite
 Rate limiting and authentication
 Automated tests, including a labelled set of malicious inputs to measure how many are blocked
 requirements.txt with pinned versions
Author

Vishaal A K · GitHub
