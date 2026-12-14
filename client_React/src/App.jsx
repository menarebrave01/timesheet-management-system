import { useEffect, useState } from "react";
import {
  apiRequest,
  bootstrapSession,
  clearAccessToken,
} from "./api/apiClient";
import AuthLanding from "./components/AuthLanding";
import SetNewPassword from "./components/SetNewPassword";
import AdminUsers from "./components/AdminUsers";
import "./App.css";

export default function App() {
  const [user, setUser] = useState(null);
  const [bootstrapping, setBootstrapping] = useState(true);
  const [activeTab, setActiveTab] = useState("home");
  const [profileData, setProfileData] = useState(null);
  const [profileError, setProfileError] = useState("");

  useEffect(() => {
    const handleExpired = () => {
      setUser(null);
      setProfileData(null);
    };
    window.addEventListener("auth:expired", handleExpired);

    // Silently restore session from HttpOnly cookie on browser reload
    bootstrapSession()
      .then((restoredUser) => {
        if (restoredUser) {
          setUser(restoredUser);
          setProfileData(restoredUser);
        }
      })
      .finally(() => setBootstrapping(false));

    return () => window.removeEventListener("auth:expired", handleExpired);
  }, []);

  const handleLogout = async () => {
    try {
      await apiRequest("POST", "auth/logout");
    } catch {
      // Ignore errors if already expired
    }
    clearAccessToken();
    setUser(null);
    setProfileData(null);
    setActiveTab("home");
  };

  const loadProfile = async () => {
    setProfileError("");
    try {
      const fresh = await apiRequest("GET", "auth/profile");
      setProfileData(fresh);
      setUser(fresh);
    } catch (err) {
      setProfileError(err.detail || "Unable to load profile.");
    }
  };

  if (bootstrapping) {
    return (
      <div className="auth-wrapper">
        <p className="muted-text">Restoring session...</p>
      </div>
    );
  }

  if (!user) {
    return (
      <AuthLanding
        onLoginSuccess={(loggedInUser) => {
          setUser(loggedInUser);
          setActiveTab("home");
        }}
      />
    );
  }

  const navItems =
    user.role === "ADMIN"
      ? [
          { id: "home", label: "Users" },
          { id: "profile", label: "Profile" },
          { id: "password", label: "Set New Password" },
        ]
      : [
          { id: "home", label: "Dashboard" },
          { id: "profile", label: "Profile" },
          { id: "password", label: "Set New Password" },
        ];

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="topbar-left">
          <span className="brand-title">Timesheet System</span>
          <span className="badge badge-role">{user.role}</span>
        </div>

        <div className="topbar-right">
          <span className="user-meta">
            <strong>{user.name}</strong> ({user.email})
          </span>
          <button type="button" className="btn btn-secondary" onClick={handleLogout}>
            Logout
          </button>
        </div>
      </header>

      <main className="main-container">
        {user.must_change_password ? (
          <SetNewPassword
            user={user}
            onCompleteAndLogout={() => {
              clearAccessToken();
              setUser(null);
            }}
          />
        ) : (
          <>
            <nav className="nav-bar">
              {navItems.map((item) => (
                <button
                  key={item.id}
                  type="button"
                  className={activeTab === item.id ? "nav-btn active" : "nav-btn"}
                  onClick={() => {
                    setActiveTab(item.id);
                    if (item.id === "profile") loadProfile();
                  }}
                >
                  {item.label}
                </button>
              ))}
            </nav>

            {activeTab === "home" && user.role === "ADMIN" && (
              <AdminUsers currentUserId={user.id} />
            )}

            {activeTab === "home" && user.role !== "ADMIN" && (
              <div className="card">
                <h2>Welcome, {user.name}</h2>
                <p className="muted-text">
                  Your <strong>{user.role}</strong> authentication and 6-digit recovery code
                  enrollment are active and verified.
                </p>
              </div>
            )}

            {activeTab === "profile" && (
              <div className="card form-card">
                <h2>My Profile</h2>
                {profileError && <div className="alert alert-error">{profileError}</div>}
                {profileData && (
                  <div className="profile-grid">
                    <div>
                      <span className="muted-text">User ID</span>
                      <p>{profileData.id}</p>
                    </div>
                    <div>
                      <span className="muted-text">Full Name</span>
                      <p>{profileData.name}</p>
                    </div>
                    <div>
                      <span className="muted-text">Email</span>
                      <p>{profileData.email}</p>
                    </div>
                    <div>
                      <span className="muted-text">Role</span>
                      <p>{profileData.role}</p>
                    </div>
                    <div>
                      <span className="muted-text">Account Status</span>
                      <p>{profileData.is_active ? "Active" : "Inactive"}</p>
                    </div>
                    <div>
                      <span className="muted-text">Recovery PIN Status</span>
                      <p>{profileData.has_recovery_code ? "Enrolled" : "Not Set"}</p>
                    </div>
                  </div>
                )}
              </div>
            )}

            {activeTab === "password" && (
              <SetNewPassword
                user={user}
                onCompleteAndLogout={() => {
                  clearAccessToken();
                  setUser(null);
                }}
              />
            )}
          </>
        )}
      </main>
    </div>
  );
}