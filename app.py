from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from database import get_db_connection, create_tables
import requests
import os

app = Flask(__name__)

app.secret_key = os.environ.get("SECRET_KEY", "local-development-secret-key")
create_tables()

API_KEY = os.environ.get("YOUTUBE_API_KEY", "")
print("API KEY LOADED:", bool(API_KEY))


# Login protection
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


# Home page
@app.route("/")
@login_required
def home():
    return render_template("index.html")


# About page
@app.route("/about")
def about():
    return render_template("about.html")


# Signup
@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if not username or not email or len(password) < 8:
            return "Please enter valid details. Password must be at least 8 characters."

        hashed_password = generate_password_hash(password)
        conn = get_db_connection()

        try:
            conn.execute(
                "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                (username, email, hashed_password)
            )
            conn.commit()
            return redirect(url_for("login"))
        except Exception:
            return "This email may already be registered."
        finally:
            conn.close()

    return render_template("signup.html")


# Login
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            return redirect(url_for("home"))

        return "Invalid email or password."

    return render_template("login.html")


# Logout
@app.route("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


# Save mood
@app.route("/save_mood", methods=["POST"])
@login_required
def save_mood():
    data = request.get_json(silent=True) or {}
    mood = data.get("mood", "").strip()

    if not mood:
        return jsonify({"error": "Mood is required"}), 400

    conn = get_db_connection()
    conn.execute(
    "INSERT INTO mood_history (mood, user_id) VALUES (?, ?)",
    (mood, session["user_id"])
)
    conn.commit()
    conn.close()

    return jsonify({"message": "Mood saved successfully!"})


# Mood history
@app.route("/mood_history")
@login_required
def mood_history():
    conn = get_db_connection()

    moods = conn.execute(
    "SELECT mood, created_at FROM mood_history WHERE user_id = ? ORDER BY id DESC LIMIT 50",
    (session["user_id"],)
).fetchall()
    conn.close()

    return render_template("history.html", moods=moods)


# Mood statistics
@app.route("/mood_stats")
@login_required
def mood_stats():
    conn = get_db_connection()

    rows = conn.execute("""
    SELECT mood, COUNT(*) AS total
    FROM mood_history
    WHERE user_id = ?
    GROUP BY mood
    ORDER BY total DESC
""", (session["user_id"],)).fetchall()
    stats = [dict(row) for row in rows]
    conn.close()

    return render_template("stats.html", stats=stats)


# Search music
@app.route("/search_music")
@login_required
def search_music():
    query = request.args.get("q", "").strip()

    if not query:
        return jsonify([])

    url = "https://www.googleapis.com/youtube/v3/search"

    params = {
        "part": "snippet",
        "q": query,
        "type": "video",
        "maxResults": 16,
        "key": API_KEY
    }

    try:
        res = requests.get(url, params=params, timeout=15)
        data = res.json()

        if res.status_code != 200:
            return jsonify({"error": "YouTube API error"}), res.status_code

    except requests.exceptions.RequestException:
        return jsonify({"error": "YouTube API connection failed"}), 502

    songs = []

    for item in data.get("items", []):
        video_id = item.get("id", {}).get("videoId")

        if video_id:
            songs.append({
                "id": video_id,
                "title": item["snippet"]["title"]
            })

    return jsonify(songs)


# Get mood-based music
@app.route("/get_music")
@login_required
def get_music():
    mood = request.args.get("mood", "relaxed").strip()

    url = "https://www.googleapis.com/youtube/v3/search"

    params = {
        "part": "snippet",
        "q": f"{mood} songs",
        "type": "video",
        "videoEmbeddable": "true",
        "maxResults": 16,
        "key": API_KEY
    }

    try:
        res = requests.get(url, params=params, timeout=(10, 45))
        data = res.json()
        print("MOOD API STATUS:", res.status_code)
        print("MOOD API RESPONSE:", data)

        if res.status_code != 200:
            return jsonify({
                "error": data.get("error", {}).get("message", "YouTube API error")
            }), res.status_code

    except requests.exceptions.Timeout:
        return jsonify({"error": "YouTube API connection timed out"}), 504

    except requests.exceptions.RequestException as e:
        return jsonify({"error": str(e)}), 502

    songs = []

    for item in data.get("items", []):
        video_id = item.get("id", {}).get("videoId")

        if video_id:
            songs.append({
                "id": video_id,
                "title": item["snippet"]["title"]
            })

    return jsonify(songs)


if __name__ == "__main__":
    app.run(debug=True)
    