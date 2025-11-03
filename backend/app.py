from flask import Flask, jsonify
from flask_cors import CORS
import psycopg2
from utils.jwt_utils import init_jwt
from routes.users import users_bp
from routes.books import books_bp
from routes.records import records_bp

app = Flask(__name__)
jwt = init_jwt(app)

app.register_blueprint(users_bp)
app.register_blueprint(books_bp)
app.register_blueprint(records_bp)


CORS(app)

DB_HOST = "192.168.1.31"
DB_PORT = "5432"
DB_NAME = "libraryms"
DB_USER = "libuser"
DB_PASS = "libpass"

def get_db_connection():
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASS
        )
        return conn
    except Exception as e:
        print("Database connection failed:", e)
        return None

@app.route("/health", methods=["GET"])
def health_check():
    conn = get_db_connection()
    if conn:
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM users;")
        result = cur.fetchone()
        cur.close()
        conn.close()
        return jsonify({
            "status": "ok",
            "db_status": "connected",
            "users_count": result[0]
        }), 200
    else:
        return jsonify({
            "status": "error",
            "db_status": "unreachable"
        }), 500

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
