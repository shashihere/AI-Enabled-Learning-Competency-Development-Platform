import axios from "axios";

const baseURL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000/api/v1/";
const api = axios.create({ baseURL });

api.interceptors.request.use((config) => {
  const token = localStorage.getItem("access_token");
  if (token) config.headers.Authorization = `Bearer ${token}`;
  return config;
});

api.interceptors.response.use(
  (res) => res,
  async (error) => {
    const req = error.config;
    if (error.response?.status === 401 && !req._retry && !req.url?.includes("auth/")) {
      const refresh = localStorage.getItem("refresh_token");
      if (refresh) {
        req._retry = true;
        try {
          const res = await axios.post(`${baseURL}auth/refresh/`, { refresh });
          localStorage.setItem("access_token", res.data.access);
          req.headers.Authorization = `Bearer ${res.data.access}`;
          return api(req);
        } catch {
          localStorage.removeItem("access_token");
          localStorage.removeItem("refresh_token");
        }
      }
    }
    return Promise.reject(error);
  }
);

export default api;
