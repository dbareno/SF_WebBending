import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import Dashboard from './pages/Dashboard'
import Production from './pages/Production'
import Furnace from './pages/Furnace'
import ProcessControl from './pages/ProcessControl'
import Cooling from './pages/Cooling'
import Auditor from './pages/Auditor'
import ConsultaSAP from './pages/ConsultaSAP'
import PowerBI from './pages/PowerBI'
import Buffer from './pages/Buffer'
import RyRPlanta from './pages/RyRPlanta'
import Alerts from './pages/Alerts'
import AutonomousBending from './pages/AutonomousBending'
import { AuthProvider } from './context/AuthContext'
import { ProtectedRoute } from './components/ProtectedRoute'
import Login from './pages/Login'
import OperativeDashboard from './pages/OperativeDashboard'
import AdminHornos from './pages/AdminHornos'

function App() {
    return (
        <AuthProvider>
            <BrowserRouter>
                <Routes>
                    {/* Rutas Públicas */}
                    <Route path="/login" element={<Login />} />

                    {/* Rutas Privadas: ADMINISTRATIVO */}
                    <Route element={<ProtectedRoute allowedRole="ADMINISTRATIVO" />}>
                        <Route path="/" element={<Layout />}>
                            <Route index element={<Navigate to="/dashboard" replace />} />
                            <Route path="dashboard" element={<Dashboard />} />
                            <Route path="production" element={<Production />} />
                            <Route path="furnace" element={<Furnace />} />
                            <Route path="process-control" element={<ProcessControl />} />
                            <Route path="cooling" element={<Cooling />} />
                            <Route path="auditor" element={<Auditor />} />
                            <Route path="sap" element={<ConsultaSAP />} />
                            <Route path="powerbi" element={<PowerBI />} />
                            <Route path="buffer" element={<Buffer />} />
                            <Route path="ryr-planta" element={<RyRPlanta />} />
                            <Route path="alerts" element={<Alerts />} />
                            <Route path="autonomous-bending" element={<AutonomousBending />} />
                            <Route path="admin-hornos" element={<AdminHornos />} />
                            <Route path="*" element={<Navigate to="/dashboard" replace />} />
                        </Route>
                    </Route>

                    {/* Rutas Privadas: OPERATIVO */}
                    <Route element={<ProtectedRoute allowedRole="OPERATIVO" />}>
                        <Route path="/operativo" element={<OperativeDashboard />} />
                    </Route>

                    {/* Fallback global */}
                    <Route path="*" element={<Navigate to="/login" replace />} />
                </Routes>
            </BrowserRouter>
        </AuthProvider>
    )
}

export default App
