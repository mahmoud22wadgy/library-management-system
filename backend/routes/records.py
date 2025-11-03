from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt, get_jwt_identity
import psycopg2
from datetime import datetime

records_bp = Blueprint("records_bp", __name__)

DB_CONFIG = {
    "host": "192.168.1.31",
    "port": "5432",
    "dbname": "libraryms",
    "user": "libuser",
    "password": "libpass"
}

def get_db():
    return psycopg2.connect(**DB_CONFIG)


# ---------------- BORROW BOOK ----------------
@records_bp.route("/borrowBook", methods=["POST"])
@jwt_required()
def borrow_book():
    claims = get_jwt()
    role = claims.get("role")
    logged_in_id = int(get_jwt_identity())

    data = request.get_json()
    book_id = data.get("bookid")
    borrower_id = data.get("userid") if role == 1 else logged_in_id  # admin can specify, user uses own id

    if not book_id:
        return jsonify({"error": "Missing bookid"}), 400

    if role == 1 and not borrower_id:
        return jsonify({"error": "Missing userid for borrow record"}), 400

    conn = get_db()
    cur = conn.cursor()

    try:
        # verify book exists and qty > 0
        cur.execute("SELECT qty FROM books WHERE id=%s", (book_id,))
        book = cur.fetchone()
        if not book:
            return jsonify({"error": "Book not found"}), 404
        if book[0] <= 0:
            return jsonify({"error": "No available copies"}), 409

        # 2️prevent active duplicate borrow
        cur.execute("""
            SELECT id FROM bookrecord
            WHERE bookid=%s AND borrowerid=%s AND actualreturndate IS NULL
        """, (book_id, borrower_id))
        if cur.fetchone():
            return jsonify({"error": "This user already borrowed this book and hasn’t returned it"}), 409

        # 3insert borrow record
        cur.execute("""
            INSERT INTO bookrecord (borrowerid, bookid, borrowdate, adminid)
            VALUES (%s, %s, %s, %s)
            RETURNING id;
        """, (borrower_id, book_id, datetime.now(), logged_in_id))
        record_id = cur.fetchone()[0]

        # decrease quantity
        cur.execute("UPDATE books SET qty = qty - 1 WHERE id=%s", (book_id,))
        conn.commit()

        return jsonify({
            "message": "Book borrowed successfully",
            "record_id": record_id,
            "borrower_id": borrower_id
        }), 201

    except psycopg2.Error as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()


# ---------------- RETURN BOOK ----------------
@records_bp.route("/returnBook", methods=["POST"])
@jwt_required()
def return_book():
    claims = get_jwt()
    role = claims.get("role")
    logged_in_id = int(get_jwt_identity())

    # Admins cannot return
    if role == 1:
        return jsonify({"error": "Admins are not allowed to return books"}), 403

    data = request.get_json()
    book_id = data.get("bookid")

    if not book_id:
        return jsonify({"error": "Missing bookid"}), 400

    conn = get_db()
    cur = conn.cursor()
    try:
        # check for an active borrow record for this user and book
        cur.execute("""
            SELECT id FROM bookrecord
            WHERE bookid=%s AND borrowerid=%s AND actualreturndate IS NULL
        """, (book_id, logged_in_id))
        record = cur.fetchone()
        if not record:
            return jsonify({"error": "No active borrow found for this book"}), 404

        # mark the record as returned
        cur.execute("""
            UPDATE bookrecord
            SET actualreturndate = %s
            WHERE id = %s
        """, (datetime.now(), record[0]))

        # increase book quantity by 1
        cur.execute("UPDATE books SET qty = qty + 1 WHERE id = %s", (book_id,))
        conn.commit()

        return jsonify({
            "message": "Book returned successfully",
            "record_id": record[0],
            "user_id": logged_in_id
        }), 200

    except psycopg2.Error as e:
        conn.rollback()
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()


# ---------------- VIEW ALL BORROW RECORDS ----------------
from datetime import datetime

@records_bp.route("/viewBorrowedBooks", methods=["GET"])
@jwt_required()
def view_borrowed_books():
    claims = get_jwt()
    role = claims.get("role")

    # Only admin can see all; user sees only their own records
    logged_in_user = int(get_jwt_identity())
    if role == 0:
        user_filter = logged_in_user
    else:
        user_filter = request.args.get("user_id", type=int)

    # Optional filters
    book_id = request.args.get("book_id", type=int)
    status = request.args.get("status")  # borrowed | available
    borrow_from = request.args.get("borrow_from")
    borrow_to = request.args.get("borrow_to")
    return_from = request.args.get("return_from")
    return_to = request.args.get("return_to")

    conn = get_db()
    cur = conn.cursor()

    try:
        # Base query
        base_query = """
            SELECT 
                b.id AS book_id,
                b.title AS book_title,
                b.qty,
                c.title AS category,
                u.id AS user_id,
                u.name AS borrower_name,
                r.borrowdate,
                r.actualreturndate,
                CASE 
                    WHEN r.actualreturndate IS NULL AND r.borrowdate IS NOT NULL THEN 'Borrowed And Not Returned'
                    WHEN r.borrowdate IS NOT NULL THEN 'Borrowed'
                    ELSE 'Not Borrowed'
                END AS status
            FROM books b
            LEFT JOIN category c ON b.categoryid = c.id
            LEFT JOIN bookrecord r ON b.id = r.bookid
            LEFT JOIN users u ON u.id = r.borrowerid
            WHERE 1=1
        """

        filters = []
        params = []

        # Dynamic filters
        if user_filter:
            filters.append("AND u.id = %s")
            params.append(user_filter)

        if book_id:
            filters.append("AND b.id = %s")
            params.append(book_id)

        # Borrowed-only books
        if status == "borrowed":
            filters.append("AND r.actualreturndate IS NULL")

        if status == "available":
            filters.append("""
                AND (
                    b.qty > 0
                    )
            """)


        if borrow_from:
            filters.append("AND r.borrowdate >= %s")
            params.append(borrow_from)

        if borrow_to:
            filters.append("AND r.borrowdate <= %s")
            params.append(borrow_to)

        if return_from:
            filters.append("AND r.actualreturndate >= %s")
            params.append(return_from)

        if return_to:
            filters.append("AND r.actualreturndate <= %s")
            params.append(return_to)

        final_query = f"""
            {base_query}
            {' '.join(filters)}
            ORDER BY r.borrowdate DESC NULLS LAST;
        """

        cur.execute(final_query, tuple(params))
        rows = cur.fetchall()

        records = [
            {
                "book_id": r[0],
                "book_title": r[1],
                "qty": r[2],
                "category": r[3],
                "user_id": r[4],
                "borrower_name": r[5],
                "borrow_date": r[6].strftime("%Y-%m-%d %H:%M:%S") if r[6] else None,
                "return_date": r[7].strftime("%Y-%m-%d %H:%M:%S") if r[7] else None,
                "status": r[8],
            }
            for r in rows
        ]

        return jsonify({"records": records, "count": len(records)}), 200

    except psycopg2.Error as e:
        return jsonify({"error": str(e)}), 400
    finally:
        cur.close()
        conn.close()

# ---------------- VIEW ALL Active BORROW RECORDS FOr Book ----------------
@records_bp.route("/getActiveBorrowers/<int:book_id>", methods=["GET"])
@jwt_required()
def get_active_borrowers(book_id):
    claims = get_jwt()
    role = claims.get("role")

    # Admins cannot return
    if role == 0:
        return jsonify({"error": "Only Admins are allowed to view these books"}), 403

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        SELECT 
            u.name, u.email, u.mobile, br.borrowdate
        FROM bookrecord br
        JOIN users u ON u.id = br.borrowerid
        WHERE br.bookid = %s AND br.actualreturndate IS NULL
        ORDER BY br.borrowdate DESC;
    """, (book_id,))
    rows = cur.fetchall()
    cur.close()
    conn.close()

    borrowers = [
        {"name": r[0], "email": r[1], "mobile": r[2], "borrow_date": r[3].strftime("%Y-%m-%d %H:%M")}
        for r in rows
    ]
    return jsonify({"borrowers": borrowers})

# ---------------- VIEW ALL USER BORROWINGS ----------------
@records_bp.route("/getMyBorrowings", methods=["GET"])
@jwt_required()
def get_my_borrowings():
    user_id = get_jwt_identity()

    conn = get_db()
    cur = conn.cursor()

    try:
        cur.execute("""
            SELECT 
                br.id,
                b.title,
                b.author,
                b.isbn,
                br.borrowdate,
                br.actualreturndate,
                b.id AS bookid
            FROM bookrecord br
            JOIN books b ON br.bookid = b.id
            WHERE br.borrowerid = %s
            ORDER BY br.borrowdate DESC;
        """, (user_id,))

        rows = cur.fetchall()

        borrowings = []
        for r in rows:
            borrowings.append({
                "record_id": r[0],
                "title": r[1],
                "author": r[2],
                "isbn": r[3],
                "borrow_date": r[4],
                "return_date": r[5],
                "status": "Returned" if r[5] else "Borrowed",
                "book_id": r[6]
            })

        return jsonify({"borrowings": borrowings}), 200

    except psycopg2.Error as e:
        return jsonify({"error": str(e)}), 500
    finally:
        cur.close()
        conn.close()
