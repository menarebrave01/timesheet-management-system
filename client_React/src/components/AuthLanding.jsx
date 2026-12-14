import { useState } from "react";
// import { apiRequest, saveAuthSession } from "../api/apiClient";
import { apiRequest, setAccessToken } from "../api/apiClient";

export default function AuthLanding({ onLoginSuccess }) {
  const [mode, setMode] = useState("login"); // "login" | "forgot"
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  // Login fields
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // Forgot password fields
  const [recoveryCode, setRecoveryCode] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");

  const switchMode = (nextMode) => {
    setMode(nextMode);
    setError("");
    setSuccessMsg("");
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setError("");
    setSuccessMsg("");

    if (!email.trim() || !password) {
      setError("Please enter both email and password.");
      return;
    }

    setLoading(true);
    try {
     const data = await apiRequest("POST", "auth/login", {
        payload: { email: email.trim(), password },
        authenticated: false,
      });
      setAccessToken(data.access_token);
      onLoginSuccess(data.user);
    } catch (err) {
      setError(err.detail || "Login failed.");
    } finally {
      setLoading(false);
    }
  };

  const handleForgotPassword = async (e) => {
    e.preventDefault();
    setError("");
    setSuccessMsg("");

    if (newPassword !== confirmPassword) {
      setError("New password and confirmation do not match.");
      return;
    }

    setLoading(true);
    try {
      const res = await apiRequest("POST", "auth/forgot-password", {
        payload: {
          email: email.trim(),
          recovery_code: recoveryCode.trim(),
          new_password: newPassword,
        },
        authenticated: false,
      });
      setSuccessMsg(res?.message || "Password reset processed.");
      setRecoveryCode("");
      setNewPassword("");
      setConfirmPassword("");
    } catch (err) {
      setError(err.detail || "Could not reset password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-wrapper">
      <div className="card auth-card">
        <div className="auth-header">
          <span className="brand-tag">TIMESHEET PORTAL</span>
          <h1>{mode === "login" ? "Sign in to your account" : "Reset your password"}</h1>
          <p className="muted-text">
            {mode === "login"
              ? "Enter your corporate credentials to continue."
              : "Use your registered email and 6-digit recovery code."}
          </p>
        </div>

        <div className="segmented-control">
          <button
            type="button"
            className={mode === "login" ? "seg-btn active" : "seg-btn"}
            onClick={() => switchMode("login")}
          >
            Login
          </button>
          <button
            type="button"
            className={mode === "forgot" ? "seg-btn active" : "seg-btn"}
            onClick={() => switchMode("forgot")}
          >
            Forgot Password
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}
        {successMsg && <div className="alert alert-success">{successMsg}</div>}

        {mode === "login" ? (
          <form onSubmit={handleLogin} className="form-stack">
            <div className="field">
              <label>Email Address</label>
              <input
                type="email"
                placeholder="name@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label>Password</label>
              <input
                type="password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </div>

            <button type="submit" className="btn btn-primary btn-full" disabled={loading}>
              {loading ? "Signing in..." : "Sign In"}
            </button>
          </form>
        ) : (
          <form onSubmit={handleForgotPassword} className="form-stack">
            <div className="field">
              <label>Registered Email</label>
              <input
                type="email"
                placeholder="name@company.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                required
              />
            </div>

            <div className="field">
              <label>6-Digit Recovery Code</label>
              <input
                type="text"
                inputMode="numeric"
                maxLength={6}
                placeholder="e.g. 482910"
                value={recoveryCode}
                onChange={(e) => setRecoveryCode(e.target.value)}
                required
              />
            </div>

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
                placeholder="Re-enter new password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
              />
            </div>

            <button type="submit" className="btn btn-primary btn-full" disabled={loading}>
              {loading ? "Resetting..." : "Reset Password"}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}