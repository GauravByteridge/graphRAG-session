import { Routes, Route } from "react-router-dom";
import GraphRAGChat from "./pages/GraphRAGChat.jsx";
import InvestigationLab from "./pages/InvestigationLab.jsx";

export default function App() {
  return (
    <Routes>
      <Route path="/" element={<GraphRAGChat />} />
      <Route path="/live-investigation" element={<InvestigationLab />} />
    </Routes>
  );
}
