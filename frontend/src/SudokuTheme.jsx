import React, { useState } from 'react';
import AvatarLlm from './AvatarLlm'; // Importez le composant créé ci-dessus
import './MagicTheme.css';

const SudokuTheme = () => {
  const [feedback, setFeedback] = useState("Bienvenue, Apprenant. Le défi commence.");
  const [loading, setLoading] = useState(false);
  
  // Simulation d'un appel API pour montrer l'effet
  const simulateLlm = () => {
    setLoading(true);
    setFeedback("");
    
    // Simulation du temps de réponse LLM
    setTimeout(() => {
      setLoading(false);
      setFeedback("J'ai analysé votre coup. Attention, il y a une contradiction dans le carré supérieur droit. La technique du 'Singleton Nu' pourrait s'appliquer ici.");
    }, 2500);
  };

  return (
    <div style={{ display: 'flex', gap: '40px', justifyContent: 'center', padding: '50px' }}>
      
      {/* Colonne Gauche : Le Jeu */}
      <div className="game-area">
        <h1 style={{color: '#ffd700', textAlign: 'center'}}>🧩 STI Sudoku — DIC9340</h1>
        
        {/* Simulation de la grille */}
        <div className="sudoku-grid" style={{display: 'grid', gridTemplateColumns: 'repeat(9, 50px)', margin: '20px auto'}}>
          {[...Array(81)].map((_, i) => (
             <div key={i} className="cell" style={{width: 50, height: 50, display: 'flex', alignItems: 'center', justifyContent: 'center'}}>
               {i === 20 ? '8' : (i === 45 ? '5' : '')}
             </div>
          ))}
        </div>

        <div style={{display: 'flex', gap: '10px', justifyContent: 'center'}}>
          <button className="btn-magic" onClick={simulateLlm}>Jouer un Coup</button>
          <button className="btn-magic" onClick={() => { setLoading(true); setTimeout(()=>{ setLoading(false); setFeedback("Regardez la ligne 4, il manque le chiffre 3."); }, 1500); }}>Demander un Indice</button>
        </div>
      </div>

      {/* Colonne Droite : L'Avatar (Le Cerveau) */}
      <div style={{width: '350px'}}>
        {/* On passe l'état de chargement et le feedback à l'avatar pour qu'il s'anime */}
        <AvatarLlm isLoading={loading} feedback={feedback} />
        
        {/* Stats Apprenant (Style Carte Magique) */}
        <div className="student-stats" style={{marginTop: '30px', padding: '20px', background: '#151525', border: '1px solid #ffd700', borderRadius: '10px'}}>
          <h3 style={{color: '#ffd700'}}> Votre Progression</h3>
          <p>Maîtrise des KC : <span style={{color: '#4169e1'}}>15%</span></p>
          <div style={{width: '100%', background: '#333', height: '10px', borderRadius: '5px'}}>
            <div style={{width: '15%', background: '#4169e1', height: '100%', borderRadius: '5px'}}></div>
          </div>
        </div>
      </div>

    </div>
  );
};

export default SudokuTheme;