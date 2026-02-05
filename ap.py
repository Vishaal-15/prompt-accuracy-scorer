import streamlit as st
from PIL import Image
import requests
import openai
import os
import pandas as pd
from io import BytesIO
import base64
import re

# ---- Security / Limits ----
MAX_FILE_SIZE = 5 * 1024 * 1024   # 5 MB
MAX_PROMPT_LENGTH = 500           # limit user prompt
MAX_NAME_LENGTH = 50              # limit name length
ALLOWED_MIME_TYPES = {"image/png", "image/jpeg", "image/jpg"}

# ---- OpenAI Setup ----
# Get API key from environment (or add to Streamlit secrets if deployed)
api_key = os.getenv("OPENAI_API_KEY") or st.secrets.get("OPENAI_API_KEY", None)

if not api_key:
    st.error("❌ OPENAI_API_KEY not found. Please set it as an environment variable or in Streamlit secrets.")
    st.stop()

client = openai.OpenAI(api_key=api_key)

# ---- Leaderboard File ----
leaderboard_file = "leaderboard.csv"

def load_leaderboard():
    if os.path.exists(leaderboard_file):
        try:
            df = pd.read_csv(leaderboard_file)
            # Ensure required columns exist; if not, reset
            expected_cols = {"Name", "Prompt", "Score"}
            if not expected_cols.issubset(df.columns):
                df = pd.DataFrame(columns=list(expected_cols))
        except Exception:
            # Corrupted file or read error → start clean
            df = pd.DataFrame(columns=["Name", "Prompt", "Score"])
    else:
        df = pd.DataFrame(columns=["Name", "Prompt", "Score"])
        df.to_csv(leaderboard_file, index=False)
    return df

def save_to_leaderboard(name, prompt, score):
    # Basic sanitization and limiting
    safe_name = name.strip()[:MAX_NAME_LENGTH]
    safe_prompt = prompt.strip()[:MAX_PROMPT_LENGTH]
    try:
        score = float(score)
    except:
        score = 0.0
    df = load_leaderboard()
    new_entry = {"Name": safe_name, "Prompt": safe_prompt, "Score": score}
    df = pd.concat([df, pd.DataFrame([new_entry])], ignore_index=True)
    df.to_csv(leaderboard_file, index=False)

def show_leaderboard():
    df = load_leaderboard()
    st.sidebar.title("🏆 Leaderboard")
    if df.empty:
        st.sidebar.write("No scores yet.")
    else:
        df_sorted = df.sort_values(by="Score", ascending=False)
        st.sidebar.dataframe(df_sorted.reset_index(drop=True))

show_leaderboard()

# ---- Main App ----
st.title("🧠 Prompt Accuracy Scorer with GPT-4o")

name = st.text_input("🧑 Enter your name:")
uploaded_file = st.file_uploader("📤 Upload your original image", type=["png", "jpg", "jpeg"])
prompt = st.text_area("📝 Enter the prompt used to generate the image:")

# ---- File validation (security) ----
if not uploaded_file:
    st.info("Please upload an original image to begin.")
    st.stop()

# Validate file size
if hasattr(uploaded_file, "size") and uploaded_file.size > MAX_FILE_SIZE:
    st.error("❌ File too large. Please upload an image smaller than 5 MB.")
    st.stop()

# Validate MIME type if available
if hasattr(uploaded_file, "type") and uploaded_file.type not in ALLOWED_MIME_TYPES:
    st.error("❌ Invalid file type. Please upload a PNG or JPEG image.")
    st.stop()

# Safely open image
try:
    original_image = Image.open(uploaded_file).convert("RGB")
except Exception:
    st.error("❌ Could not read the uploaded image. Please upload a valid image file.")
    st.stop()

st.image(original_image, caption="🖼️ Original Image", use_column_width=True)

if st.button("🎨 Generate and Score"):
    # ---- Input validation ----
    if not prompt.strip() or not name.strip():
        st.warning("⚠️ Please fill out both name and prompt.")
        st.stop()

    if len(name.strip()) > MAX_NAME_LENGTH:
        st.warning(f"⚠️ Name too long. Please keep it under {MAX_NAME_LENGTH} characters.")
        st.stop()

    if len(prompt.strip()) > MAX_PROMPT_LENGTH:
        st.warning(f"⚠️ Prompt too long. Please keep it under {MAX_PROMPT_LENGTH} characters.")
        st.stop()

    try:
        with st.spinner("⏳ Generating image using DALL·E 3..."):
            response = client.images.generate(
                model="dall-e-3",
                prompt=prompt.strip(),
                n=1,
                size="1024x1024",
                quality="standard"
            )
            image_url = response.data[0].url

            # Security: ensure HTTPS URL
            if not image_url.startswith("https://"):
                st.error("❌ Invalid image URL returned by API.")
                st.stop()

            # Add timeout to avoid hanging
            img_resp = requests.get(image_url, timeout=10)
            img_resp.raise_for_status()
            generated_image = Image.open(BytesIO(img_resp.content)).convert("RGB")
            st.image(generated_image, caption="🎨 Generated Image", use_column_width=True)

        st.info("🔍 Scoring with GPT-4o using both images...")

        # Convert both images to base64 for GPT-4o input
        def image_to_base64(img):
            buffered = BytesIO()
            img.save(buffered, format="PNG")
            return base64.b64encode(buffered.getvalue()).decode("utf-8")

        original_base64 = image_to_base64(original_image)
        generated_base64 = image_to_base64(generated_image)

        messages = [
            {
                "role": "system",
                "content": (
                    "You are an expert image evaluator trained to compare how well AI-generated images "
                    "match a given prompt. Always respond strictly in the requested format with a score "
                    "between 0 and 100."
                )
            },
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": f"""Compare the following images:
1. The original image (intended result)
2. A generated image based on this prompt: "{prompt.strip()}"

Give a similarity score between 0 and 100 and a short reason.

Respond ONLY in this format:
Score: <number>
Reason: <brief reason>"""
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{original_base64}"
                        }
                    },
                    {
                        "type": "image_url",
                        "image_url": {
                            "url": f"data:image/png;base64,{generated_base64}"
                        }
                    }
                ]
            }
        ]

        chat_response = client.chat.completions.create(
            model="gpt-4o",
            messages=messages
        )

        gpt_reply = chat_response.choices[0].message.content.strip()

        # ---- Safer score parsing and clamping ----
        score = 0.0
        match = re.search(r"Score:\s*([0-9]+(?:\.[0-9]+)?)", gpt_reply)
        if match:
            try:
                score = float(match.group(1))
                # Clamp between 0 and 100
                score = max(0.0, min(100.0, score))
            except:
                score = 0.0
                gpt_reply += "\n⚠️ Unable to parse numeric score. Defaulted to 0."
        else:
            gpt_reply += "\n⚠️ Unable to find 'Score:' in response. Defaulted to 0."

        st.success("✅ GPT-4o Scoring Result")
        st.markdown(gpt_reply)

        # Save score to leaderboard (sanitized)
        save_to_leaderboard(name, prompt, score)
        st.success("🎉 Score saved to leaderboard!")
        show_leaderboard()

    except requests.exceptions.RequestException:
        st.error("❌ Network error while fetching the generated image. Please try again.")
    except Exception:
        # Do not leak internal errors to the user
        st.error("❌ An unexpected error occurred while processing your request. Please try again.")
