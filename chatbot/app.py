from flask import Flask, render_template, request, jsonify, session, redirect
from google import genai
from dotenv import load_dotenv
import os
import uuid
import firebase_admin
from firebase_admin import credentials, firestore

# Load .env file
load_dotenv()

# Initialize Firebase
cred = credentials.Certificate("firebase-key.json")
if not firebase_admin._apps:
    firebase_admin.initialize_app(cred)

# Firestore database
db = firestore.client()

# Create Flask app
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "studybuddy_secret_key_123")

# Get Gemini API key
api_key = os.getenv("GEMINI_API_KEY")

if not api_key:
    raise ValueError("GEMINI_API_KEY is not set in .env file")

# Connect to Gemini
client = genai.Client(api_key=api_key)


# 1. Main Route - Always opens Login Page directly
@app.route("/")
def home():
    return render_template("login.html")


# 2. Login Route
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        data = request.get_json() or {}
        username = data.get("username", "").strip()
        if username:
            session["username"] = username
            return jsonify({"status": "success", "username": username})
        return jsonify({"error": "Invalid username"}), 400
    return render_template("login.html")


# 3. Logout Route (Deletes Session and Redirects to Login)
@app.route("/logout")
def logout():
    session.clear()
    return redirect("/")


# 4. Chat Page Route (Protected: requires active session)
@app.route("/chat-page")
def chat_page():
    if "username" not in session:
        return redirect("/")
    return render_template("index.html")


# 5. Create New Chat API Endpoint
@app.route("/new-chat", methods=["POST"])
def create_new_chat():
    try:
        username = session.get("username")
        if not username:
            return jsonify({"error": "Unauthorized"}), 401

        new_chat_id = str(uuid.uuid4())

        db.collection("users").document(username).collection("chats").document(
            new_chat_id
        ).set(
            {
                "created_at": firestore.SERVER_TIMESTAMP,
                "title": "New Conversation",
            }
        )

        session["current_chat_id"] = new_chat_id
        return jsonify({"status": "success", "chat_id": new_chat_id})
    except Exception as e:
        print("New Chat Error:", e)
        return jsonify({"error": str(e)}), 500


# 6. Get List of Logged-in User's Previous Chats
@app.route("/get-chats", methods=["GET"])
def get_chats():
    try:
        username = session.get("username")
        if not username:
            return jsonify({"chats": []})

        docs = (
            db.collection("users")
            .document(username)
            .collection("chats")
            .order_by("created_at", direction=firestore.Query.DESCENDING)
            .stream()
        )

        chats = []
        for doc in docs:
            data = doc.to_dict()
            chats.append(
                {
                    "chat_id": doc.id,
                    "title": data.get("title", "New Conversation"),
                }
            )
        return jsonify({"chats": chats, "current_user": username})
    except Exception as e:
        print("Get Chats Error:", e)
        return jsonify({"error": str(e)}), 500


# 7. Chat API Endpoint
@app.route("/chat", methods=["POST"])
def chat():
    try:
        data = request.get_json() or {}
        user_message = data.get("message", "").strip()
        chat_id = data.get("chat_id") or session.get("current_chat_id")
        username = session.get("username")

        if not username:
            return jsonify({"reply": "Session expired. Please login again."}), 401

        if not user_message:
            return jsonify({"reply": "Please enter your question."})

        # Generate a new chat_id if not present
        if not chat_id:
            chat_id = str(uuid.uuid4())
            session["current_chat_id"] = chat_id
            db.collection("users").document(username).collection(
                "chats"
            ).document(chat_id).set(
                {
                    "created_at": firestore.SERVER_TIMESTAMP,
                    "title": user_message[:25] + "...",
                }
            )

        prompt = f"""
You are StudyBuddy AI, an intelligent and friendly student study assistant.

Your job is to help students with:
- Exam preparation
- Study planning
- Time management
- Important topics
- Concept explanations
- Practice questions
- Revision strategies
- Doubt clarification
- Motivation and study guidance

When introducing yourself, always refer to yourself as StudyBuddy AI.
Give clear, simple and useful answers.
If the student asks an academic question, explain it step-by-step when needed.

Student's question:
{user_message}
"""

        response = client.models.generate_content(
            model="gemini-3.6-flash", contents=prompt
        )

        db.collection("users").document(username).collection(
            "chats"
        ).document(chat_id).collection("messages").add(
            {
                "user_message": user_message,
                "bot_reply": response.text,
                "timestamp": firestore.SERVER_TIMESTAMP,
            }
        )

        return jsonify({"reply": response.text, "chat_id": chat_id})

    except Exception as e:
        print("Error:", e)
        return jsonify({"reply": f"Error: {str(e)}"}), 500


# 8. Get Messages for a Specific Chat ID
@app.route("/get-messages/<chat_id>", methods=["GET"])
def get_messages(chat_id):
    try:
        username = session.get("username")
        if not username:
            return jsonify({"messages": []})

        docs = (
            db.collection("users")
            .document(username)
            .collection("chats")
            .document(chat_id)
            .collection("messages")
            .order_by("timestamp")
            .stream()
        )

        messages = []
        for doc in docs:
            data = doc.to_dict()
            messages.append(
                {
                    "user_message": data.get("user_message", ""),
                    "bot_reply": data.get("bot_reply", ""),
                }
            )
        return jsonify({"messages": messages})
    except Exception as e:
        print("Get Messages Error:", e)
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(
        host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True
    )