import { useEffect, useState } from "react";
import { apiRequest } from "../api/apiClient";

export default function AdminUsers({ currentUserId }) {
  const [users, setUsers] = useState([]);
  const [loadingList, setLoadingList] = useState(false);

  // Create form state
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("PROJECT_MANAGER");
  const [submitting, setSubmitting] = useState(false);

  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const fetchUsers = async () => {
    setLoadingList(true);
    try {
      const data = await apiRequest("GET", "users/");
      setUsers(data || []);
    } catch (err) {
      setError(err.detail || "Failed to load users.");
    } finally {
      setLoadingList(false);
    }
  };

  useEffect(() => {
    fetchUsers();
  }, []);

  const handleCreateUser = async (e) => {
    e.preventDefault();
    setError("");
    setSuccessMsg("");

    if (!name.trim() || !email.trim() || !password) {
      setError("All fields are required.");
      return;
    }

    setSubmitting(true);
    try {
      const created = await apiRequest("POST", "users/", {
        payload: {
          name: name.trim(),
          email: email.trim(),
          password,
          role,
        },
      });
      setSuccessMsg(
        `Created ${created.role} account for ${created.email} (ID: ${created.id}).`
      );
      setName("");
      setEmail("");
      setPassword("");
      await fetchUsers();
    } catch (err) {
      setError(err.detail || "Failed to create user.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleToggleActive = async (targetUser) => {
    setError("");
    setSuccessMsg("");
    const action = targetUser.is_active ? "deactivate" : "activate";
    try {
      await apiRequest("PATCH", `users/${targetUser.id}/${action}`);
      setSuccessMsg(`User ${targetUser.email} has been ${action}d.`);
      await fetchUsers();
    } catch (err) {
      setError(err.detail || `Failed to ${action} user.`);
    }
  };

  return (
    <div className="admin-grid">
      <div className="card">
        <h2>Create Account</h2>
        <p className="muted-text">
          New accounts will be required to change their temporary password on first login.
        </p>

        {error && <div className="alert alert-error">{error}</div>}
        {successMsg && <div className="alert alert-success">{successMsg}</div>}

        <form onSubmit={handleCreateUser} className="form-stack">
          <div className="field">
            <label>Full Name</label>
            <input
              type="text"
              placeholder="Priya Manager"
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <label>Email Address</label>
            <input
              type="email"
              placeholder="pm@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <label>Temporary Password</label>
            <input
              type="password"
              placeholder="Min 8 chars, upper, lower, number, symbol"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
            />
          </div>

          <div className="field">
            <label>Role</label>
            <select value={role} onChange={(e) => setRole(e.target.value)}>
              <option value="PROJECT_MANAGER">PROJECT_MANAGER</option>
              <option value="ADMIN">ADMIN</option>
            </select>
          </div>

          <button type="submit" className="btn btn-primary" disabled={submitting}>
            {submitting ? "Creating..." : "Create User"}
          </button>
        </form>
      </div>

      <div className="card">
        <div className="section-header">
          <h2>Directory ({users.length})</h2>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={fetchUsers}
            disabled={loadingList}
          >
            {loadingList ? "Refreshing..." : "Refresh"}
          </button>
        </div>

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Name</th>
                <th>Email</th>
                <th>Role</th>
                <th>Status</th>
                <th>Temp PW</th>
                <th>Recovery</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {users.length === 0 ? (
                <tr>
                  <td colSpan="8" className="empty-cell">
                    No users found.
                  </td>
                </tr>
              ) : (
                users.map((u) => (
                  <tr key={u.id}>
                    <td>{u.id}</td>
                    <td className="fw-medium">{u.name}</td>
                    <td>{u.email}</td>
                    <td>
                      <span className="badge badge-role">{u.role}</span>
                    </td>
                    <td>
                      <span
                        className={
                          u.is_active ? "badge badge-active" : "badge badge-inactive"
                        }
                      >
                        {u.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td>{u.must_change_password ? "Pending" : "Done"}</td>
                    <td>{u.has_recovery_code ? "Enrolled" : "Not set"}</td>
                    <td>
                      {u.id !== currentUserId ? (
                        <button
                          type="button"
                          className="btn btn-small btn-secondary"
                          onClick={() => handleToggleActive(u)}
                        >
                          {u.is_active ? "Deactivate" : "Activate"}
                        </button>
                      ) : (
                        <span className="muted-text">Current</span>
                      )}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}