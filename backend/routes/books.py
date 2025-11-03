from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt, get_jwt_identity
import psycopg2

books_bp = Blueprint("books_bp", __name__)

DB_CONFIG = {
    "host": "192.168.1.31",
    "port": "5432",
    "dbname": "libraryms",
    "user": "libuser",
    "password": "libpass"
}

def get_db():
    return psycopg2.connect(**DB_CONFIG)


# ---------------- ADD CATEGORY ----------------
@books_bp.route("/addBookCategory", methods=["POST"])
@jwt_required()
def add_book_category():
    claims = get_jwt()
    if claims.get("role") != 1:
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json()
    title = (data.get("title") or "").strip()

    if not title:
        return jsonify({"error": "Missing or empty category title"}), 400

    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("SELECT id FROM category WHERE LOWER(title)=LOWER(%s)", (title,))
        if cur.fetchone():
            return jsonify({"error": "Category already exists"}), 409

        cur.execute("INSERT INTO category (title) VALUES (%s) RETURNING id;", (title,))
        new_id = cur.fetchone()[0]
        conn.commit()
        return jsonify({"message": "Category added", "category_id": new_id}), 201
    except psycopg2.Error as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()

# ---------------- GET CATEGORIES ----------------
@books_bp.route("/getCategories", methods=["GET"])
@jwt_required()
def get_categories():
    conn = get_db()
    cur = conn.cursor()
    cur.execute("SELECT id, title FROM category ORDER BY title;")
    rows = cur.fetchall()
    cur.close()
    conn.close()

    return jsonify({"categories": [{"id": r[0], "title": r[1]} for r in rows]})


# ---------------- ADD BOOK ----------------
@books_bp.route("/addBook", methods=["POST"])
@jwt_required()
def add_book():
    claims = get_jwt()
    if claims.get("role") != 1:
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json()
    title = (data.get("title") or "").strip()
    author = (data.get("author") or "").strip()
    isbn = (data.get("isbn") or "").strip()
    categoryid = data.get("categoryid")
    qty = data.get("qty")

    # Validate non-empty and non-null fields
    if not title or not author or not isbn or categoryid is None or qty is None:
        return jsonify({"error": "Missing or empty required fields"}), 400

    # Validate qty numeric and >= 0
    try:
        qty = int(qty)
        if qty <= 0:
            return jsonify({"error": "Quantity must be > 0"}), 400
    except ValueError:
        return jsonify({"error": "Quantity must be a valid number"}), 400

    conn = get_db()
    cur = conn.cursor()
    try:
        # Check category exists
        cur.execute("SELECT id FROM category WHERE id=%s", (categoryid,))
        if not cur.fetchone():
            return jsonify({"error": "Category not found"}), 404

        # Check ISBN duplication
        cur.execute("SELECT id FROM books WHERE isbn=%s", (isbn,))
        if cur.fetchone():
            return jsonify({"error": "Book with same ISBN already exists"}), 409

        cur.execute("""
            INSERT INTO books (title, author, categoryid, isbn, qty)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING id;
        """, (title, author, categoryid, isbn, qty))
        new_id = cur.fetchone()[0]
        conn.commit()
        return jsonify({"message": "Book added", "book_id": new_id}), 201
    except psycopg2.Error as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()


# ---------------- UPDATE BOOK ----------------
@books_bp.route("/updateBook/<int:book_id>", methods=["PUT"])
@jwt_required()
def update_book(book_id):
    claims = get_jwt()
    if claims.get("role") != 1:
        return jsonify({"error": "Unauthorized"}), 403

    data = request.get_json()
    fields, values = [], []

    for key in ["title", "author", "categoryid", "isbn", "qty"]:
        if key in data:
            value = data[key]
            if isinstance(value, str):
                value = value.strip()

            # Validate non-empty for string fields
            if key in ["title", "author", "isbn"] and not value:
                return jsonify({"error": f"{key} cannot be empty"}), 400

            # Validate qty >= 0
            if key == "qty":
                try:
                    value = int(value)
                    if value <= 0:
                        return jsonify({"error": "Quantity must be > 0"}), 400
                except ValueError:
                    return jsonify({"error": "Quantity must be a number"}), 400

            fields.append(f"{key} = %s")
            values.append(value)

    if not fields:
        return jsonify({"error": "No valid fields to update"}), 400

    # Check ISBN uniqueness if changed
    if "isbn" in data:
        isbn = data["isbn"].strip()
        conn_check = get_db()
        cur_check = conn_check.cursor()
        cur_check.execute("SELECT id FROM books WHERE isbn=%s AND id<>%s", (isbn, book_id))
        if cur_check.fetchone():
            cur_check.close()
            conn_check.close()
            return jsonify({"error": "ISBN already used by another book"}), 409
        cur_check.close()
        conn_check.close()

    values.append(book_id)
    query = f"UPDATE books SET {', '.join(fields)} WHERE id = %s"

    conn = get_db()
    cur = conn.cursor()
    cur.execute(query, values)
    conn.commit()
    cur.close()
    conn.close()

    return jsonify({"message": "Book updated"}), 200

#-----------------Get Books For User-----------
@books_bp.route("/getBooksForUser", methods=["GET"])
@jwt_required()
def get_books_for_user():
    claims = get_jwt()
    user_id = int(get_jwt_identity())
    role = claims.get("role")
     # Admins cannot return
    if role == 1:
        return jsonify({"error": "Admins are not allowed to rrun this function"}), 403

    conn = get_db()
    cur = conn.cursor()

    try:
        # Get all books + indicate if this user has an active borrow
        cur.execute("""
            SELECT 
                b.id, b.title, b.author, c.title AS category,
                b.qty,
                COALESCE(
                    (SELECT COUNT(*) 
                     FROM bookrecord r 
                     WHERE r.bookid = b.id AND r.actualreturndate IS NULL),
                    0
                ) AS active_borrowers,
                EXISTS(
                    SELECT 1 
                    FROM bookrecord r2
                    WHERE r2.bookid = b.id 
                      AND r2.borrowerid = %s
                      AND r2.actualreturndate IS NULL
                ) AS user_has_borrowed
                ,c.id AS categoryid
            FROM books b
            LEFT JOIN category c ON c.id = b.categoryid
            ORDER BY b.id;
        """, (user_id,))
        rows = cur.fetchall()

        books = []
        for r in rows:
            books.append({
                "id": r[0],
                "title": r[1],
                "author": r[2],
                "category": r[3],
                "qty": r[4],
                "active_borrowers": r[5],
                "user_has_borrowed": bool(r[6]),
                "categoryid": r[7]
            })

        return jsonify({"books": books}), 200

    except Exception as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()



# ---------------- DELETE BOOK ----------------
@books_bp.route("/deleteBook/<int:book_id>", methods=["DELETE"])
@jwt_required()
def delete_book(book_id):
    claims = get_jwt()
    if claims.get("role") != 1:
        return jsonify({"error": "Unauthorized"}), 403

    conn = get_db()
    cur = conn.cursor()
    try:
        # Check if book exists in any transaction (borrow/return)
        cur.execute("SELECT id FROM bookrecord WHERE bookid=%s LIMIT 1;", (book_id,))
        if cur.fetchone():
            return jsonify({"error": "Cannot delete book with existing transactions"}), 409

        cur.execute("DELETE FROM books WHERE id=%s RETURNING id;", (book_id,))
        deleted = cur.fetchone()
        conn.commit()

        if deleted:
            return jsonify({"message": "Book deleted"}), 200
        else:
            return jsonify({"error": "Book not found"}), 404
    except psycopg2.Error as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()

# ---------------- GET ALL BOOKS ----------------
@books_bp.route("/getAllBooks", methods=["GET"])
# @jwt_required()
def get_all_books():
    # claims = get_jwt()
    # role = claims.get("role")

    
    conn = get_db()
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT 
                b.id,
                b.title,
                b.author,
                b.isbn,
                b.qty,
                c.title AS category,
                COALESCE(COUNT(br.id) FILTER (WHERE br.actualreturndate IS NULL), 0) AS active_borrowers,
                c.id AS categoryid
            FROM books b
            LEFT JOIN category c ON b.categoryid = c.id
            LEFT JOIN bookrecord br ON br.bookid = b.id
            GROUP BY b.id, b.title, b.author, b.isbn, b.qty, c.title,c.id 
            ORDER BY b.id;
        """)
        rows = cur.fetchall()

        books = [
            {
                "id": r[0],
                "title": r[1],
                "author": r[2],
                "isbn": r[3],
                "qty": r[4],
                "category": r[5],
                "active_borrowers": r[6],
                "categoryid": r[7]
            }
            for r in rows
        ]

        return jsonify({"books": books}), 200

    except psycopg2.Error as e:
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()
