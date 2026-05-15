import React, { useState } from 'react';
import AvatarLlm from './AvatarLlm';
import './MagicTheme.css';
import './App.css';

const API_BASE = 'http://localhost:8000';

function App() {
  const [sessionId, setSessionId] = useState(null);
  const [grid, setGrid] = useState(Array(9).fill(null).map(() => Array(9).fill(0)));
  const [puzzle, setPuzzle] = useState(Array(9).fill(null).map(() => Array(9).fill(0)));
  const [selectedCell, setSelectedCell] = useState(null);
  const [feedback, setFeedback] = useState(
    "Bienvenue, Apprenant. Le Grand Sage Raphaël veillera sur votre apprentissage."
  );
  const [loading, setLoading] = useState(false);
  const [difficulty, setDifficulty] = useState('easy');
  const [conflicts, setConflicts] = useState([]);
  const [studentModel, setStudentModel] = useState(null);
  const [gameComplete, setGameComplete] = useState(false);

  const startNewGame = async () => {
    setLoading(true);
    try {
      const response = await fetch(`${API_BASE}/session`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ difficulty })
      });
      const data = await response.json();
      setSessionId(data.session_id);
      setPuzzle(data.puzzle);
      setGrid(data.puzzle.map(row => [...row]));
      setStudentModel(data.student_model);
      setFeedback(`Nouvelle partie — niveau ${difficulty}.`);
      setGameComplete(false);
      setConflicts([]);
      setSelectedCell(null);
    } catch (error) {
      setFeedback('Erreur de connexion au serveur');
    }
    setLoading(false);
  };

  const playMove = async (row, col, value) => {
    if (!sessionId || puzzle[row][col] !== 0) return;
    setLoading(true);
    try {
      const response = await fetch(`${API_BASE}/session/${sessionId}/move`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ row, col, value })
      });
      const data = await response.json();
      if (response.ok) {
        const newGrid = grid.map(r => [...r]);
        newGrid[row][col] = value;
        setGrid(newGrid);
        setStudentModel(data.student_model);
        setFeedback(data.feedback);
        setConflicts(data.conflicts || []);
        if (data.game_complete) {
          setGameComplete(true);
          setFeedback('🎉 Félicitations ! Sudoku résolu.');
        }
      } else {
        setFeedback(data.detail || 'Coup invalide');
      }
    } catch (error) {
      setFeedback('Erreur réseau');
    }
    setLoading(false);
  };

  const requestHint = async () => {
    if (!sessionId) return;
    setLoading(true);
    try {
      const response = await fetch(`${API_BASE}/session/${sessionId}/hint`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ row: null, col: null })
      });
      const data = await response.json();
      if (response.ok) {
        setFeedback(data.feedback);
        setStudentModel(data.student_model);
        if (data.target_cell) setSelectedCell(data.target_cell);
      }
    } catch (error) {
      setFeedback('Erreur demande d’indice');
    }
    setLoading(false);
  };

  const handleCellClick = (row, col) => {
    if (puzzle[row][col] === 0) setSelectedCell([row, col]);
  };

  const handleNumberInput = async (num) => {
    if (selectedCell && !gameComplete) {
      await playMove(selectedCell[0], selectedCell[1], num);
    }
  };

  const isConflict = (row, col) => conflicts.some(([r, c]) => r === row && c === col);

  const renderCell = (row, col) => {
    const value = grid[row][col];
    const isGiven = puzzle[row][col] !== 0;
    const isSelected = selectedCell && selectedCell[0] === row && selectedCell[1] === col;
    const hasConflict = isConflict(row, col);
    let cellClass = 'cell';
    if (isGiven) cellClass += ' cell-given';
    if (isSelected) cellClass += ' cell-selected';
    if (hasConflict) cellClass += ' cell-conflict';
    if (value !== 0 && !hasConflict) cellClass += ' cell-filled';
    const borderRight = (col + 1) % 3 === 0 && col < 8 ? 'border-right-thick' : '';
    const borderBottom = (row + 1) % 3 === 0 && row < 8 ? 'border-bottom-thick' : '';
    return (
      <div key={`${row}-${col}`} className={`${cellClass} ${borderRight} ${borderBottom}`}
           onClick={() => handleCellClick(row, col)}>
        {value !== 0 ? value : ''}
      </div>
    );
  };

  return (
    <div className="app">
      <header className="header">
        <h1>🧩 STI Sudoku — DIC9340</h1>
        <p className="subtitle">Système Tutoriel Intelligent avec Raphaël</p>
      </header>

      <div className="main-container">
        {/* Panneau de contrôle à gauche */}
        <div className="control-panel">
          <div className="section">
            <h3>📜 Nouvelle Quête</h3>
            <select value={difficulty} onChange={(e) => setDifficulty(e.target.value)} disabled={loading}>
              <option value="easy">Facile (Débutant)</option>
              <option value="medium">Moyen (Intermédiaire)</option>
              <option value="hard">Difficile (Expert)</option>
            </select>
            <button className="btn btn-primary" onClick={startNewGame} disabled={loading}>
              {loading ? 'Chargement...' : "🗡️ Commencer"}
            </button>
          </div>

          <div className="section">
            <h3>🔢 Pavé Runique</h3>
            <div className="numpad">
              {[1,2,3,4,5,6,7,8,9].map(num => (
                <button key={num} className="num-btn" onClick={() => handleNumberInput(num)}
                        disabled={!selectedCell || loading || gameComplete}>{num}</button>
              ))}
              <button className="num-btn num-btn-clear" onClick={() => selectedCell && playMove(selectedCell[0], selectedCell[1], 0)}
                      disabled={!selectedCell || loading || gameComplete}>Effacer</button>
            </div>
          </div>

          <div className="section">
            <button className="btn btn-hint" onClick={requestHint} disabled={!sessionId || loading || gameComplete}>
              💡 Demander un indice
            </button>
          </div>

          {studentModel && (
            <div className="section student-model">
              <h3>📊 Grimoire de Connaissances</h3>
              <div className="stats">
                <div className="stat"><span className="stat-label">Niveau</span><span className="stat-value">{studentModel.level}</span></div>
                <div className="stat"><span className="stat-label">Coups</span><span className="stat-value">{studentModel.total_moves}</span></div>
                <div className="stat"><span className="stat-label">Précision</span><span className="stat-value">{Math.round((studentModel.accuracy || 0) * 100)}%</span></div>
              </div>
              <div className="kc-tracking">
                <h4>Techniques maîtrisées</h4>
                {Object.entries(studentModel.mastered_techniques || {}).map(([kc, score]) => (
                  <div key={kc} className="kc-item">
                    <span className="kc-name">{kc.replace('_', ' ')}</span>
                    <div className="kc-bar"><div className="kc-progress" style={{ width: `${Math.min(score * 100, 100)}%` }} /></div>
                    <span className="kc-score">{(score * 100).toFixed(0)}%</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        {/* Partie droite : grille + avatar au-dessus */}
        <div className="grid-container">
          {/* Avatar ET feedback maintenant au-dessus de la grille */}
          <AvatarLlm isLoading={loading} feedback={feedback} />

          <div className="sudoku-grid">
            {Array(9).fill(null).map((_, row) => (
              <React.Fragment key={row}>
                {Array(9).fill(null).map((_, col) => renderCell(row, col))}
              </React.Fragment>
            ))}
          </div>

          {gameComplete && (
            <div className="game-complete-overlay">
              <div className="game-complete-message">
                <h2>🎉 Victoire !</h2>
                <button className="btn btn-primary" onClick={startNewGame}>Nouvelle Quête</button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

export default App;