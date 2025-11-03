import { useEffect, useState } from "react";
import api from "../utils/axios";
import Layout from "../components/Layout";

export default function Books() {
  const [books, setBooks] = useState([]);
  const [search, setSearch] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);
  const [role, setRole] = useState(null);
  const [categories, setCategories] = useState([]);
  const [editingBook, setEditingBook] = useState(null);
  const [formData, setFormData] = useState({
    title: "",
    author: "",
    category: "",
    qty: ""
  });

  const [borrowers, setBorrowers] = useState([]);
  const [selectedBook, setSelectedBook] = useState(null);

  const [newBook, setNewBook] = useState({
    title: "",
    author: "",
    categoryid: "",
    isbn: "",
    qty: ""
  });



  useEffect(() => {
    const token = localStorage.getItem("token");
    const storedRole = localStorage.getItem("role");

    if (!token) {
      window.location.href = "/libraryms/login";
      return;
    }

    const roleInt = storedRole ? parseInt(storedRole) : 0;
    setRole(roleInt);
    fetchBooks(roleInt);
    fetchCategories(); 
  }, []);

  // Fetch books depending on role
  const fetchBooks = async (userRole) => {
    try {
      const res =
        userRole === 1
          ? await api.get("/getAllBooks") // admin route
          : await api.get("/getBooksForUser"); // user-specific route

      setBooks(res.data.books || []);
    } catch (err) {
      console.error(err);
      setError("Failed to load books.");
    } finally {
      setLoading(false);
    }
  };

  const fetchCategories = async () => {
  try {
    const res = await api.get("/getCategories");
    setCategories(res.data.categories || []);
  } catch (err) {
    console.error("Failed to load categories", err);
  }
};

  const handleSearch = (e) => setSearch(e.target.value.toLowerCase());

  // User borrow action
  const handleBorrow = async (bookId) => {
    try {
      // console.log(bookId);
      const res = await api.post("/borrowBook", { bookid: bookId });
      alert(res.data.message || "Book borrowed successfully");
      fetchBooks(role);
    } catch (err) {
      alert(err.response?.data?.error || "Failed to borrow book");
    }
  };

  // Admin delete
  const handleDelete = async (bookId) => {
    if (!confirm("Are you sure you want to delete this book?")) return;
    try {
      const res = await api.delete(`/deleteBook/${bookId}`);
      alert(res.data.message || "Book deleted successfully");
      fetchBooks(role);
    } catch (err) {
      alert(err.response?.data?.error || "Failed to delete book");
    }
  };

  const openEditModal = async (book) => {
    const bs = (await import("bootstrap/dist/js/bootstrap.bundle.min.js")).default;

    setEditingBook(book);
    setFormData({
      title: book.title,
      author: book.author,
      categoryid: book.categoryid,
      isbn: book.isbn,
      qty: book.qty
      
    });
    // console.log(book);
    const modal = new bs.Modal(document.getElementById("editBookModal"));
    modal.show();
  };
  //Admin edit
  const handleEditSubmit = async () => {
    try {
      const res = await api.put(`/updateBook/${editingBook.id}`, {...formData});
      alert(res.data.message || "Book updated successfully");
      const bs = (await import("bootstrap/dist/js/bootstrap.bundle.min.js")).default;
      const modal = bs.Modal.getInstance(document.getElementById("editBookModal"));
      modal.hide();

      fetchBooks(role);
    } catch (err) {
      console.log(err);
      alert(err.response?.data?.error || "Failed to update book");
    }
  };

  const showBorrowers = async (book) => {
    try {
      const bs = (await import("bootstrap/dist/js/bootstrap.bundle.min.js")).default;
      setSelectedBook(book);

      const res = await api.get(`/getActiveBorrowers/${book.id}`);
      setBorrowers(res.data.borrowers || []);

      const modal = new bs.Modal(document.getElementById("borrowersModal"));
      modal.show();
    } catch (err) {
      alert("Failed to load borrowers");
      console.error(err);
    }
  };

  const openAddModal = async () => {
    const bs = (await import("bootstrap/dist/js/bootstrap.bundle.min.js")).default;
    const modal = new bs.Modal(document.getElementById("addBookModal"));
    modal.show();
  };

  const handleAddSubmit = async () => {
  try {
    const res = await api.post("/addBook", newBook);
    alert(res.data.message || "Book added successfully");

    // Close modal
    const bs = (await import("bootstrap/dist/js/bootstrap.bundle.min.js")).default;
    const modal = bs.Modal.getInstance(document.getElementById("addBookModal"));
    modal.hide();

    // Refresh books
    fetchBooks(role);

    // Reset form
    setNewBook({ title: "", author: "", categoryid: "", isbn: "", qty: "" });
  } catch (err) {
    alert(err.response?.data?.error || "Failed to add book");
  }
  };



  if (loading) return <p className="text-center mt-5">Loading books...</p>;
  if (error) return <p className="text-danger text-center mt-5">{error}</p>;
  
  const filteredBooks = books.filter(
    (b) =>
      b.title.toLowerCase().includes(search) ||
      b.author.toLowerCase().includes(search) ||
      b.category.toLowerCase().includes(search)
  );

  return (
    <Layout>
      {/* EDIT BOOK MODAL */}
      <div
        className="modal fade"
        id="editBookModal"
        tabIndex="-1"
        aria-labelledby="editBookModalLabel"
        aria-hidden="true"
      >
        <div className="modal-dialog">
          <div className="modal-content">
            <div className="modal-header">
              <h5 className="modal-title" id="editBookModalLabel">
                Edit Book
              </h5>
              <button
                type="button"
                className="btn-close"
                data-bs-dismiss="modal"
                aria-label="Close"
              ></button>
            </div>
            <div className="modal-body">
              <input
                type="text"
                className="form-control mb-2"
                placeholder="Title"
                value={formData.title}
                onChange={(e) => setFormData({ ...formData, title: e.target.value })}
              />
              <input
                type="text"
                className="form-control mb-2"
                placeholder="Author"
                value={formData.author}
                onChange={(e) => setFormData({ ...formData, author: e.target.value })}
              />

              <select
                className="form-select mb-2"
                value={formData.categoryid || ""}
                onChange={(e) =>
                  setFormData({ ...formData, categoryid: parseInt(e.target.value) })
                }
              >
                <option value="">Select category...</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.title}
                  </option>
                ))}
              </select>

              <input
                type="text"
                className="form-control mb-2"
                placeholder="ISBN"
                value={formData.isbn || ""}
                onChange={(e) => setFormData({ ...formData, isbn: e.target.value })}
              />
              <input
                type="number"
                className="form-control mb-2"
                placeholder="Quantity"
                value={formData.qty}
                onChange={(e) => setFormData({ ...formData, qty: e.target.value })}
              />
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                data-bs-dismiss="modal"
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-primary"
                onClick={handleEditSubmit}
              >
                Save Changes
              </button>
            </div>
          </div>
        </div>
      </div>
      {/* Borrowers MODAL */}
      <div
        className="modal fade"
        id="borrowersModal"
        tabIndex="-1"
        aria-labelledby="borrowersModalLabel"
        aria-hidden="true"
      >
        <div className="modal-dialog modal-lg">
          <div className="modal-content">
            <div className="modal-header">
              <h5 className="modal-title" id="borrowersModalLabel">
                Active Borrowers {selectedBook ? `for "${selectedBook.title}"` : ""}
              </h5>
              <button
                type="button"
                className="btn-close"
                data-bs-dismiss="modal"
                aria-label="Close"
              ></button>
            </div>
            <div className="modal-body">
              {borrowers.length === 0 ? (
                <p className="text-muted">No active borrowers for this book.</p>
              ) : (
                <div className="table-responsive">
                  <table className="table table-striped align-middle">
                    <thead className="table-light">
                      <tr>
                        <th>Name</th>
                        <th>Email</th>
                        <th>Mobile</th>
                        <th>Borrow Date</th>
                      </tr>
                    </thead>
                    <tbody>
                      {borrowers.map((b, i) => (
                        <tr key={i}>
                          <td>{b.name}</td>
                          <td>{b.email}</td>
                          <td>{b.mobile}</td>
                          <td>{b.borrow_date}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
      {/* ADD NEW BOOK MODAL */}
      <div
        className="modal fade"
        id="addBookModal"
        tabIndex="-1"
        aria-labelledby="addBookModalLabel"
        aria-hidden="true"
      >
        <div className="modal-dialog">
          <div className="modal-content">
            <div className="modal-header">
              <h5 className="modal-title" id="addBookModalLabel">
                Add New Book
              </h5>
              <button
                type="button"
                className="btn-close"
                data-bs-dismiss="modal"
                aria-label="Close"
              ></button>
            </div>
            <div className="modal-body">
              <input
                type="text"
                className="form-control mb-2"
                placeholder="Title"
                value={newBook.title}
                onChange={(e) => setNewBook({ ...newBook, title: e.target.value })}
              />
              <input
                type="text"
                className="form-control mb-2"
                placeholder="Author"
                value={newBook.author}
                onChange={(e) => setNewBook({ ...newBook, author: e.target.value })}
              />
              <select
                className="form-select mb-2"
                value={newBook.categoryid}
                onChange={(e) =>
                  setNewBook({ ...newBook, categoryid: parseInt(e.target.value) })
                }
              >
                <option value="">Select category...</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.title}
                  </option>
                ))}
              </select>
              <input
                type="text"
                className="form-control mb-2"
                placeholder="ISBN"
                value={newBook.isbn}
                onChange={(e) => setNewBook({ ...newBook, isbn: e.target.value })}
              />
              <input
                type="number"
                className="form-control mb-2"
                placeholder="Quantity"
                value={newBook.qty}
                onChange={(e) => setNewBook({ ...newBook, qty: e.target.value })}
              />
            </div>
            <div className="modal-footer">
              <button
                type="button"
                className="btn btn-secondary"
                data-bs-dismiss="modal"
              >
                Cancel
              </button>
              <button
                type="button"
                className="btn btn-success"
                onClick={handleAddSubmit}
              >
                Add Book
              </button>
            </div>
          </div>
        </div>
      </div>


      {/* BOOK GRID */}
      <div className="container mt-3">
        <div className="d-flex justify-content-between align-items-center mb-3">
          <h3>Books Library</h3>
          <div className="d-flex">
            <input
              type="text"
              className="form-control me-2"
              placeholder="Search by title, author, or category..."
              value={search}
              onChange={handleSearch}
            />
            <button className="btn btn-outline-secondary" onClick={() => fetchBooks(role)}>
              Refresh
            </button>
          </div>
        </div>

        {role === 1 && (
          <div className="text-end mb-3">
            <button className="btn btn-success" onClick={openAddModal}>
              + Add New Book
            </button>
          </div>
        )}



        <div className="table-responsive">
          <table className="table table-hover align-middle">
            <thead className="table-dark">
              <tr>
                <th>ID</th>
                <th>Title</th>
                <th>Author</th>
                <th>Category</th>
                <th>ISBN</th>
                <th>Qty</th>
                <th>Active Borrowers</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {filteredBooks.length === 0 ? (
                <tr>
                  <td colSpan="7" className="text-center text-muted py-4">
                    No books found.
                  </td>
                </tr>
              ) : (
                filteredBooks.map((b) => (
                  <tr key={b.id}>
                    <td>{b.id}</td>
                    <td className="fw-semibold">{b.title}</td>
                    <td>{b.author}</td>
                    <td>{b.category}</td>
                    <td>{b.isbn}</td>

                    <td>
                      {b.qty > 0 ? (
                        <span className="badge bg-success">{b.qty}</span>
                      ) : (
                        <span className="badge bg-danger">Out</span>
                      )}
                    </td>
                    
                    <td>
                      {role === 1 && b.active_borrowers > 0 ? (
                        <button
                          className="btn btn-link p-0"
                          style={{ textDecoration: "underline", color: "#0d6efd" }}
                          onClick={() => showBorrowers(b)}
                        >
                          {b.active_borrowers}
                        </button>
                      ) : (
                        b.active_borrowers
                      )}
                    </td>



                    <td>
                      {role === 1 ? (
                        <>
                          <button
                            className="btn btn-sm btn-warning me-2"
                            onClick={() => openEditModal(b)}
                          >
                            Edit
                          </button>

                          <button
                            className="btn btn-sm btn-danger"
                            onClick={() => handleDelete(b.id)}
                          >
                            Delete
                          </button>
                        </>
                      ) : (
                        <>
                          {b.user_has_borrowed ? (
                            <span className="text-muted small">
                              Already borrowed
                            </span>
                          ) : b.qty > 0 ? (
                            <button
                              className="btn btn-sm btn-primary"
                              onClick={() => handleBorrow(b.id)}
                            >
                              Borrow
                            </button>
                          ) : (
                            <span className="text-muted small">
                              Not available
                            </span>
                          )}
                        </>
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
