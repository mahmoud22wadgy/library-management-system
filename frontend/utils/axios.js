import axios from "axios";

// Create Axios instance
const api = axios.create({
  baseURL: "https://192.168.1.28/flask",  // Flask proxy base
  headers: { "Content-Type": "application/json" }
});

// Automatically attach JWT token if present
api.interceptors.request.use((config) => {
  if (typeof window !== "undefined") {
    const token = localStorage.getItem("token");
    if (token) config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export default api;
