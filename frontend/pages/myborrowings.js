import { useEffect, useState } from "react";
import api from "../utils/axios";
import Layout from "../components/Layout";

export default function MyBorrowings() {
  const [borrowings, setBorrowings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    const token = localStorage.getItem("token");
    const role = localStorage.getItem("role");
    if (!token || role !== "0") {
      window.location.href = "/libraryms/login";
      return;
    }
    fetchBorrowings();
  }, []);

  const fetchBorrowings = async () => {
    try {
      const res = await api.get("/getMyBorrowings");
      setBorrowings(res.data.borrowings || []);
    } catch (err) {
      console.error(err);
      setError("Failed to load borrowings.");
    } finally {
      setLoading(false);
    }
  };


const handleReturn = async (bookId) => {
  if (!confirm("Are you sure you want to return this book?")) return;
  try {
    const res = await api.post("/returnBook", { bookid: bookId });
    alert(res.data.message);
    fetchBorrowings();
  } catch (err) {
    alert(err.response?.data?.error || "Failed to return book");
  }
};


  if (loading) return <p className="text-center mt-5">Loading your borrowings...</p>;
  if (error) return <p className="text-danger text-center mt-5">{error}</p>;

  return (
    <Layout>
      <div className="container mt-4">
        <h3 className="mb-4">My Borrowings</h3>
        <div className="table-responsive">
          <table className="table table-hover align-middle">
            <thead className="table-dark">
              <tr>
                <th>Title</th>
                <th>Author</th>
                <th>ISBN</th>
                <th>Borrow Date</th>
                <th>Return Date</th>
                <th>Status</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {borrowings.length === 0 ? (
                <tr>
                  <td colSpan="7" className="text-center text-muted py-3">
                    You haven’t borrowed any books yet.
                  </td>
                </tr>
              ) : (
                borrowings.map((b) => (
                  <tr key={b.record_id}>
                    <td>{b.title}</td>
                    <td>{b.author}</td>
                    <td>{b.isbn}</td>
                    <td>{new Date(b.borrow_date).toLocaleDateString()}</td>
                    <td>{b.return_date ? new Date(b.return_date).toLocaleDateString() : "—"}</td>
                    <td>
                      {b.status === "Borrowed" ? (
                        <span className="badge bg-warning text-dark">Borrowed</span>
                      ) : (
                        <span className="badge bg-success">Returned</span>
                      )}
                    </td>
                    <td>
                      {b.status === "Borrowed" && (
                        <button
                          className="btn btn-sm btn-success"
                          onClick={() => handleReturn(b.book_id)}
                        >
                          Return
                        </button>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </Layout>
  );
}
