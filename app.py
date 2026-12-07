from flask import Flask, render_template

from routes.generation_routes import bp as generation_bp
from routes.video_routes import bp as video_bp
from routes.youtube_routes import bp as youtube_bp

app = Flask(__name__)
app.register_blueprint(generation_bp)
app.register_blueprint(video_bp)
app.register_blueprint(youtube_bp)


@app.get("/")
def index():
    return render_template("index.html")


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, threaded=True)
