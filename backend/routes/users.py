from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity,get_jwt
import psycopg2
import bcrypt

from utils.jwt_utils import generate_token

users_bp = Blueprint("users_bp", __name__)

DB_CONFIG = {
    "host": "192.168.1.31",
    "port": "5432",
    "dbname": "libraryms",
    "user": "libuser",
    "password": "libpass"
}

def get_db():
    return psycopg2.connect(**DB_CONFIG)

# ---------------- LOGIN ----------------
@users_bp.route("/authenticate", methods=["POST"])
def authenticate():
    data = request.get_json()
    email = data.get("email")
    password = data.get("password")

    if not email or not password:
        return jsonify({"error": "Missing email or password"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, password, role, name FROM users WHERE email=%s", (email,))
    user = cur.fetchone()
    cur.close()
    conn.close()

    if user and bcrypt.checkpw(password.encode('utf-8'), user[1].encode('utf-8')):
        token = generate_token(user[0], user[2])
        return jsonify({"token": token, "role": user[2], "name": user[3]}), 200
    else:
        return jsonify({"error": "Invalid credentials"}), 401

# ---------------- ADD USER ----------------
@users_bp.route("/addUser", methods=["POST"])
@jwt_required()
def add_user():
    claims = get_jwt()
    user_id = get_jwt_identity()
    # current_user = get_jwt_identity()
    if claims.get("role") != 1:
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json()
    name = data.get("name")
    email = data.get("email")
    mobile = data.get("mobile")
    password = data.get("password")
    role = data.get("role", 0)

    if not all([name, email, password]):
        return jsonify({"error": "Missing required fields"}), 400

    hashed = bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')

    conn = get_db()
    cur = conn.cursor()
    try:
        # Check if email already exists
        cur.execute("SELECT id FROM users WHERE email=%s", (email,))
        if cur.fetchone():
            return jsonify({"error": "Email already exists"}), 409

        cur.execute("""
            INSERT INTO users (name, email, mobile, password, role)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id;
        """, (name, email, mobile, hashed, role))
        new_id = cur.fetchone()[0]
        conn.commit()
        return jsonify({"message": "User added", "user_id": new_id}), 201
    except psycopg2.Error as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()


# ---------------- UPDATE USER ----------------
@users_bp.route("/updateUser/<int:user_id>", methods=["PUT"])
@jwt_required()
def update_user(user_id):
    claims = get_jwt()
    current_user_id = get_jwt_identity()
    # current_user = get_jwt_identity()
    if claims.get("role") != 1:
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json()
    fields, values = [], []

    # Handle only allowed fields
    for key in ["name", "email", "mobile", "role"]:
        if key in data and data[key] is not None:
            # For email, ensure uniqueness before update
            if key == "email":
                conn_check = get_db()
                cur_check = conn_check.cursor()
                cur_check.execute("SELECT id FROM users WHERE email=%s AND id<>%s", (data[key], user_id))
                if cur_check.fetchone():
                    cur_check.close()
                    conn_check.close()
                    return jsonify({"error": "Email already exists"}), 409
                cur_check.close()
                conn_check.close()

            fields.append(f"{key} = %s")
            values.append(data[key])

    if not fields:
        return jsonify({"error": "No fields to update"}), 400

    values.append(user_id)
    query = f"UPDATE users SET {', '.join(fields)} WHERE id = %s"

    conn = get_db()
    cur = conn.cursor()
    cur.execute(query, values)
    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"message": "User updated"}), 200


# ---------------- DELETE USER ----------------
@users_bp.route("/deleteUser/<int:user_id>", methods=["DELETE"])
@jwt_required()
def delete_user(user_id):
    claims = get_jwt()
    current_user_id = get_jwt_identity()
    # current_user = get_jwt_identity()
    if claims.get("role") != 1:
        return jsonify({"error": "Unauthorized"}), 403

    conn = get_db()
    cur = conn.cursor()
    cur.execute("DELETE FROM users WHERE id=%s RETURNING id;", (user_id,))
    deleted = cur.fetchone()
    conn.commit()
    cur.close()
    conn.close()

    if deleted:
        return jsonify({"message": "User deleted"}), 200
    else:
        return jsonify({"error": "User not found"}), 404



# ---------------- VIEW ALL Users ----------------
@users_bp.route("/users", methods=["GET"])
@jwt_required()
def view_borrow_records():
    claims = get_jwt()
    if claims.get("role") != 1:
        return jsonify({"error": "Unauthorized"}), 403

    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("""
                    SELECT 
                        u.id,
                        u.name,
                        u.email,
                        u.mobile,
                        CASE WHEN u.role = 1 THEN 'Admin' ELSE 'User' END AS role_label,

                        -- Active borrows (only count if a real row exists)
                        COALESCE(SUM(CASE 
                            WHEN br.id IS NOT NULL AND br.actualreturndate IS NULL THEN 1 ELSE 0 
                        END), 0) AS borrowed_count,

                        -- Completed returns
                        COALESCE(SUM(CASE 
                            WHEN br.id IS NOT NULL AND br.actualreturndate IS NOT NULL THEN 1 ELSE 0 
                        END), 0) AS returned_count,

                        TO_CHAR(MAX(br.borrowdate), 'YYYY-MM-DD HH24:MI:SS') AS last_borrow_date,
                        TO_CHAR(MAX(br.actualreturndate), 'YYYY-MM-DD HH24:MI:SS') AS last_return_date

                    FROM users u
                    LEFT JOIN bookrecord br 
                    ON br.borrowerid = u.id
                    GROUP BY u.id, u.name, u.email, u.mobile, u.role
                    ORDER BY u.id;


            ;
        """)
        rows = cur.fetchall()

        records = [
            {
                "id": r[0],
                "name": r[1],
                "email": r[2],
                "mobile": r[3],
                "role": r[4],
                "borrowed_books": r[5],
                "returned_books": r[6],
                "last_borrow_date": r[7],
                "last_return_date": r[8],
            }
            for r in rows
        ]

        return jsonify({"records": records}), 200
    except psycopg2.Error as e:
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()
