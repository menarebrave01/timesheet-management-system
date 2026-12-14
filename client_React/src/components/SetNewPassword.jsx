import { useState } from "react";
import { apiRequest } from "../api/apiClient";

export default function SetNewPassword({ user, onCompleteAndLogout }) {
  const [currentPassword, setCurrentPassword] = useState("");
  const [recoveryCode, setRecoveryCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [enrolledCode, setEnrolledCode] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const hasCode = Boolean(user?.has_recovery_code);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }

    const payload = {
      current_password: currentPassword,
      new_password: newPassword,
    };
    if (hasCode) {
      payload.recovery_code = recoveryCode.trim();
    }

    setLoading(true);
    try {
      const res = await apiRequest("POST", "auth/reset-password", {
        payload,
        authenticated: true,
      });

      if (res?.recovery_code) {
        setEnrolledCode(res.recovery_code);
      } else {
        onCompleteAndLogout();
      }
    } catch (err) {
      setError(err.detail || "Failed to update password.");
    } finally {
      setLoading(false);
    }
  };

  if (enrolledCode) {
    return (
      <div className="card form-card">
        <h2>Save Your 6-Digit Recovery Code</h2>
        <div className="alert alert-success">
          Password updated successfully. Your account is now active.
        </div>
        <div className="recovery-box">
          <span className="muted-text">ONE-TIME RECOVERY PIN</span>
          <div className="recovery-digits">{enrolledCode}</div>
          <p className="muted-text">
            Write this 6-digit code down now. For your security, it will never be displayed again.
          </p>
        </div>
        <button
          type="button"
          className="btn btn-primary btn-full"
          onClick={onCompleteAndLogout}
        >
          I have saved my recovery code &rarr; Go to Login
        </button>
      </div>
    );
  }

  return (
    <div className="card form-card">
      <h2>Set New Password</h2>

      {user?.must_change_password && (
        <div className="alert alert-warning">
          Action required: You must replace your temporary password before accessing the workspace.
        </div>
      )}

      {error && <div className="alert alert-error">{error}</div>}

      <form onSubmit={handleSubmit} className="form-stack">
        <div className="field">
          <label>Account Email</label>
          <input type="email" value={user?.email || ""} disabled />
        </div>

        <div className="field">
          <label>Current Password</label>
          <input
            type="password"
            value={currentPassword}
            onChange={(e) => setCurrentPassword(e.target.value)}
            required
          />
        </div>

        {hasCode && (
          <div className="field">
            <label>Existing 6-Digit Recovery Code</label>
            <input
              type="text"
              inputMode="numeric"
              maxLength={6}
              placeholder="6-digit PIN"
              value={recoveryCode}
              onChange={(e) => setRecoveryCode(e.target.value)}
              required
            />
          </div>
        )}

        <div className="field">
          <label>New Password</label>
          <input
            type="password"
            placeholder="Min 8 chars, upper, lower, number, symbol"
            value={newPassword}
            onChange={(e) => setNewPassword(e.target.value)}
            required
          />
        </div>

        <div className="field">
          <label>Confirm New Password</label>
          <input
            type="password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
            required
          />
        </div>

        <button type="submit" className="btn btn-primary" disabled={loading}>
          {loading ? "Updating..." : "Update Password"}
        </button>
      </form>
    </div>
  );
}