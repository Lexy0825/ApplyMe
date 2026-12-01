import { Navigate, Route, Routes } from "react-router-dom";
import AppShell from "./components/AppShell";
import Protected from "./components/Protected";
import PublicShell from "./components/PublicShell";
import Admin from "./pages/Admin";
import Compliance from "./pages/Compliance";
import Confirm from "./pages/Confirm";
import Dashboard from "./pages/Dashboard";
import Derisk from "./pages/Derisk";
import JobDetail from "./pages/JobDetail";
import JobNew from "./pages/JobNew";
import Landing from "./pages/Landing";
import Login from "./pages/Login";
import Onboarding from "./pages/Onboarding";
import Pricing from "./pages/Pricing";
import Signup from "./pages/Signup";

export default function App() {
  return (
    <Routes>
      <Route element={<PublicShell />}>
        <Route path="/" element={<Landing />} />
        <Route path="/accedi" element={<Login />} />
        <Route path="/iscriviti" element={<Signup />} />
        <Route path="/conferma" element={<Confirm />} />
        <Route path="/prezzi" element={<Pricing />} />
        <Route path="/compliance" element={<Compliance />} />
        <Route path="/derisk" element={<Derisk />} />
      </Route>
      <Route element={<Protected />}>
        <Route element={<AppShell />}>
          <Route path="/dashboard" element={<Dashboard />} />
          <Route path="/onboarding" element={<Onboarding />} />
          <Route path="/annunci/nuovo" element={<JobNew />} />
          <Route path="/annunci/:id" element={<JobDetail />} />
          <Route path="/admin" element={<Admin />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
