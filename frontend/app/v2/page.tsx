// "use client";

// import React, { useState } from "react";
// import "./page.css";

// function CameraIcon() {
//   return (
//     <svg viewBox="0 0 24 24" fill="none" width="13" height="13">
//       <rect
//         x="3"
//         y="6"
//         width="18"
//         height="13"
//         rx="3"
//         stroke="currentColor"
//         strokeWidth="1.5"
//       />
//       <path d="M8 6l1.5-2h5L16 6" stroke="currentColor" strokeWidth="1.5" />
//       <circle cx="12" cy="12.5" r="3" stroke="currentColor" strokeWidth="1.5" />
//     </svg>
//   );
// }

// function KeyboardIcon() {
//   return (
//     <svg viewBox="0 0 24 24" width="20" height="20" fill="none">
//       <rect
//         x="2.5"
//         y="5"
//         width="19"
//         height="14"
//         rx="2"
//         stroke="currentColor"
//         strokeWidth="1.7"
//       />
//       <path
//         d="M6 9h1m3 0h1m3 0h1m3 0h1M6 12h1m3 0h1m3 0h1m3 0h1M8 15h8"
//         stroke="currentColor"
//         strokeWidth="1.5"
//         strokeLinecap="round"
//       />
//     </svg>
//   );
// }

// function WaveformIcon() {
//   return (
//     <svg viewBox="0 0 28 28" width="28" height="28" fill="none">
//       <path
//         d="M4 11v6M9 7v14M14 4v20M19 9v10M24 11v6"
//         stroke="white"
//         strokeWidth="2.5"
//         strokeLinecap="round"
//       />
//     </svg>
//   );
// }

// function CloseIcon() {
//   return (
//     <svg viewBox="0 0 24 24" width="25" height="25" fill="none">
//       <path
//         d="M4 4l16 16M20 4L4 20"
//         stroke="currentColor"
//         strokeWidth="2"
//         strokeLinecap="round"
//       />
//     </svg>
//   );
// }

// const problems = [
//   "Start nahi ho rahi, kick maar par bhi nahi chalti.",
//   "Start nahi ho rahi, kick maar par bhi nahi chalti.",
//   "Start nahi ho rahi, kick maar par bhi nahi chalti.",
//   "Start nahi ho rahi, kick maar par bhi nahi chalti.",
// ];

// function ProblemCard() {
//   return (
//     <div className="problem-card">
//       <div className="problem-heading">Problem Card</div>

//       <div className="problem-content">
//         <div className="vehicle-details">
//           <div>
//             <div className="vehicle-number">UP32AB1234</div>
//           </div>

//           <div className="vehicle-brand">
//             <span>Honda</span>
//             <strong>Activa 6G</strong>
//           </div>
//         </div>

//         <div className="problems-label">PROBLEMS</div>

//         <div className="problems-list">
//           {problems.map((problem, index) => (
//             <div className="problem-row" key={index}>
//               <span className="problem-dot" />
//               <span className="problem-text">{problem}</span>
//               <button className="camera-button" aria-label="View problem image">
//                 <CameraIcon />
//               </button>
//             </div>
//           ))}
//         </div>

//         <div className="problem-actions">
//           <button className="redo-button">Redo</button>
//           <button className="confirm-button">Confirm</button>
//         </div>
//       </div>
//     </div>
//   );
// }

// export default function Page() {
//   const [mode, setMode] = useState<"scribe" | "mentor">("scribe");
//   const [recording, setRecording] = useState(false);
//   const [keyboardOpen, setKeyboardOpen] = useState(false);

//   return (
//     <main className="app-screen">
//       {/* Status bar */}
//       <div className="status-bar">
//         <span className="status-time">9:41</span>

//         <div className="status-icons">
//           <svg width="19" height="15" viewBox="0 0 19 15">
//             <path
//               d="M1 14V9h3v5M6 14V6h3v8M11 14V3h3v11M16 14V1h2v13"
//               fill="currentColor"
//             />
//           </svg>
//           <svg width="19" height="15" viewBox="0 0 19 15" fill="none">
//             <path d="M1 5C5.5 1 13.5 1 18 5L9.5 14L1 5Z" fill="currentColor" />
//           </svg>
//           <div className="battery-icon">
//             <div />
//           </div>
//         </div>
//       </div>

//       {/* Header */}
//       <header className="app-header">
//         <div className="mode-selector">
//           <button
//             className={`mode-label ${mode === "scribe" ? "active" : ""}`}
//             onClick={() => setMode("scribe")}
//           >
//             Scribe
//           </button>

//           <button
//             className={`mode-switch ${mode === "mentor" ? "mentor-active" : ""}`}
//             onClick={() => setMode(mode === "scribe" ? "mentor" : "scribe")}
//             aria-label="Toggle Scribe and Mentor mode"
//           >
//             <span />
//           </button>

//           <button
//             className={`mode-label ${mode === "mentor" ? "active" : ""}`}
//             onClick={() => setMode("mentor")}
//           >
//             Mentor
//           </button>
//         </div>

//         <button className="profile-avatar" aria-label="Profile">
//           <span>U</span>
//         </button>
//       </header>

//       {/* Conversation */}
//       <section className="conversation">
//         <div className="chat-messages">
//           <div className="chat-bubble user-message">
//             Bhai, Activa start nahi ho rahi. Kick maar raha hoon, phir bhi nahi.
//           </div>

//           <div className="chat-bubble assistant-message">
//             समझ गया. सबसे पहले बैटरी और एयर फिल्टर चेक करते हैं.
//           </div>

//           <ProblemCard />
//         </div>
//       </section>

//       {/* Bottom controls */}
//       <footer className="recording-controls">
//         <button
//           className={`control-button keyboard-button ${keyboardOpen ? "selected" : ""}`}
//           onClick={() => setKeyboardOpen(!keyboardOpen)}
//           aria-label="Open keyboard"
//         >
//           <KeyboardIcon />
//         </button>

//         <button
//           className={`record-button ${recording ? "recording" : ""}`}
//           onClick={() => setRecording(!recording)}
//           aria-label={recording ? "Stop recording" : "Start recording"}
//         >
//           <WaveformIcon />
//         </button>

//         <button className="control-button close-button" aria-label="Close">
//           <CloseIcon />
//         </button>
//       </footer>
//     </main>
//   );
// }
