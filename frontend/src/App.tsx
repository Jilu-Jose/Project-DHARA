import { lazy } from 'react';
import { Route, Routes } from 'react-router-dom';
import { Layout } from './components/Layout';
import { ProtectedRoute } from './components/ProtectedRoute';

const Landing = lazy(() => import('./pages/Landing'));
const LiveMap = lazy(() => import('./pages/LiveMap'));
const Subbasins = lazy(() => import('./pages/Subbasins'));
const SubbasinDetail = lazy(() => import('./pages/SubbasinDetail'));
const Alerts = lazy(() => import('./pages/Alerts'));
const Audit = lazy(() => import('./pages/Audit'));
const Events = lazy(() => import('./pages/Events'));
const Admin = lazy(() => import('./pages/Admin'));
const Performance = lazy(() => import('./pages/Performance'));
const HowItWorks = lazy(() => import('./pages/HowItWorks'));
const DataSources = lazy(() => import('./pages/DataSources'));
const About = lazy(() => import('./pages/About'));
const Login = lazy(() => import('./pages/Login'));
const NotFound = lazy(() => import('./pages/NotFound'));

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<Landing />} />
        <Route path="map" element={<LiveMap />} />
        <Route path="subbasins" element={<Subbasins />} />
        <Route path="subbasins/:id" element={<SubbasinDetail />} />
        <Route path="alerts" element={<ProtectedRoute><Alerts /></ProtectedRoute>} />
        <Route path="events" element={<ProtectedRoute roles={['viewer', 'official', 'admin']}><Events /></ProtectedRoute>} />
        <Route path="audit" element={<ProtectedRoute><Audit /></ProtectedRoute>} />
        <Route path="admin" element={<ProtectedRoute roles={['admin']}><Admin /></ProtectedRoute>} />
        <Route path="performance" element={<Performance />} />
        <Route path="how-it-works" element={<HowItWorks />} />
        <Route path="data-sources" element={<DataSources />} />
        <Route path="about" element={<About />} />
        <Route path="login" element={<Login />} />
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
