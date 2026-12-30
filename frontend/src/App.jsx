import { useEffect } from "react";
import { Route, Routes, useLocation } from "react-router-dom";
import Navbar from "./components/Navbar";
import Footer from "./components/Footer";
import { SosLauncher } from "./components/Sos";
import ProtectedRoute from "./components/ProtectedRoute";
import Home from "./pages/Home";
import Login from "./pages/Login";
import Register from "./pages/Register";
import Search from "./pages/Search";
import MapPage from "./pages/MapPage";
import PlaceDetails from "./pages/PlaceDetails";
import Assessment from "./pages/Assessment";
import SubmitReport from "./pages/SubmitReport";
import Dashboard from "./pages/Dashboard";
import Profile from "./pages/Profile";
import AdminDashboard from "./pages/AdminDashboard";
import AdminSafety from "./pages/AdminSafety";
import Analytics from "./pages/Analytics";
import NotFound from "./pages/NotFound";
import FacilityDashboard from "./pages/campus/FacilityDashboard";
import FacilityDetails from "./pages/campus/FacilityDetails";
import CampusAdmin from "./pages/campus/CampusAdmin";
import InspectionDashboard from "./pages/campus/InspectionDashboard";
import InspectionDetails from "./pages/campus/InspectionDetails";
import MaintenanceDashboard from "./pages/campus/MaintenanceDashboard";
import MaintenanceDetails from "./pages/campus/MaintenanceDetails";
import EmergencyQueue from "./pages/campus/EmergencyQueue";

function ScrollToTop() {
  const { pathname } = useLocation();
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "auto" });
  }, [pathname]);
  return null;
}

export default function App() {
  return (
    <>
      <a className="skip-link" href="#main-content">
        Skip to main content
      </a>
      <ScrollToTop />
      <Navbar />
      <main id="main-content" className="site-main" tabIndex={-1}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/search" element={<Search />} />
          <Route path="/map" element={<MapPage />} />
          <Route path="/places/:id" element={<PlaceDetails />} />
          <Route path="/places/:id/assessment" element={<Assessment />} />
          <Route
            path="/reports/new"
            element={
              <ProtectedRoute>
                <SubmitReport />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <Dashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/profile"
            element={
              <ProtectedRoute>
                <Profile />
              </ProtectedRoute>
            }
          />
          <Route path="/facilities" element={<FacilityDashboard />} />
          <Route path="/facilities/:id" element={<FacilityDetails />} />
          <Route
            path="/inspections"
            element={
              <ProtectedRoute>
                <InspectionDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/inspections/:id"
            element={
              <ProtectedRoute>
                <InspectionDetails />
              </ProtectedRoute>
            }
          />
          <Route
            path="/maintenance"
            element={
              <ProtectedRoute>
                <MaintenanceDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/maintenance/:id"
            element={
              <ProtectedRoute>
                <MaintenanceDetails />
              </ProtectedRoute>
            }
          />
          <Route
            path="/emergency"
            element={
              <ProtectedRoute>
                <EmergencyQueue />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/campus"
            element={
              <ProtectedRoute admin>
                <CampusAdmin />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin"
            element={
              <ProtectedRoute admin>
                <AdminDashboard />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/analytics"
            element={
              <ProtectedRoute admin>
                <Analytics />
              </ProtectedRoute>
            }
          />
          <Route
            path="/admin/safety"
            element={
              <ProtectedRoute admin>
                <AdminSafety />
              </ProtectedRoute>
            }
          />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>
      <Footer />
      <SosLauncher />
    </>
  );
}
