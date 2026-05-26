import { Routes, Route } from 'react-router-dom'
import { Dashboard } from './pages/Dashboard'
import { CaseDetail } from './pages/CaseDetail'
import { SupervisorApproval } from './pages/SupervisorApproval'
import { TeleCaller } from './pages/TeleCaller'
import { Approvals } from './pages/Approvals'
import { Activity } from './pages/Activity'
import { Executions } from './pages/Executions'

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Dashboard />} />
      <Route path="/cases/:loanId" element={<CaseDetail />} />
      <Route path="/cases/:loanId/approve" element={<SupervisorApproval />} />
      <Route path="/cases/:loanId/tele" element={<TeleCaller />} />
      <Route path="/approvals" element={<Approvals />} />
      <Route path="/activity" element={<Activity />} />
      <Route path="/executions" element={<Executions />} />
    </Routes>
  )
}
