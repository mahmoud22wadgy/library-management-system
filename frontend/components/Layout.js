import Link from "next/link";
import { useEffect, useState } from "react";

export default function Layout({ children }) {
  const [role, setRole] = useState(null);
  const [name, setName] = useState(null);
  // Load role from localStorage once on mount
  useEffect(() => {
    if (typeof window !== "undefined") {
      const storedRole = localStorage.getItem("role");
      const storedName = localStorage.getItem("name");

      setRole(storedRole !== null ? parseInt(storedRole) : null);
      setName(storedName);

    }
  }, []);

  // Logout: clear localStorage and redirect
  const handleLogout = () => {
    localStorage.clear();
    window.location.href = "/libraryms/login";
  };

  return (
    <div className="container py-3">
      <nav className="navbar navbar-expand-lg navbar-dark bg-dark rounded mb-4 px-3">
        <a className="navbar-brand fw-bold text-light" href="#">
          Library Management
        </a>

        <div className="collapse navbar-collapse">
          <ul className="navbar-nav me-auto mb-2 mb-lg-0">
            <li className="nav-item">
              <Link href="/books" className="nav-link">Books</Link>
            </li>

            {role === 0 && (
              <>
                <li className="nav-item">
                  <Link href="/myborrowings" className="nav-link">My Borrowings</Link>
                </li>
              </>
            )}

            {role === 1 && (
              <>
                
                {/* <li className="nav-item">
                  <Link href="/managebookings" className="nav-link">All Bookings</Link>
                </li> */}
              </>
            )}
          </ul>
            <div className="fw-bold text-light">Welcome, {name}</div>
          <button
            onClick={handleLogout}
            className="btn btn-outline-light btn-sm ms-2"
          >
            Logout
          </button>
        </div>
      </nav>

      <main>{children}</main>
    </div>
  );
}
