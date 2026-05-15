import React from 'react';
import './MagicTheme.css';

const AvatarLlm = ({ isLoading, feedback }) => {
  const isSpeaking = !!feedback && !isLoading;
  const isThinking = isLoading;

  return (
    <div className="avatar-container">
      {/* Cercle magique décoratif */}
      <div className={`magic-circle ${isThinking ? 'active' : ''}`} />

      <img
        src="/images/raphael.png"
        alt="Raphaël - Le Grand Sage"
        className={`avatar-img ${isSpeaking ? 'speaking' : isThinking ? 'thinking' : ''}`}
        onError={(e) => {
          e.target.src =
            "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Ccircle cx='50' cy='50' r='45' fill='%23ffd700'/%3E%3Ctext x='50' y='60' text-anchor='middle' font-size='40'%3E🧙%3C/text%3E%3C/svg%3E";
        }}
      />

      {/* Bulle de feedback - style parchemin */}
      <div className="feedback-panel">
        <h4 className="feedback-title">
          {isLoading
            ? "🔮 Raphaël consulte les arcanes"
            : "🧙‍♂️ Raphaël, le Grand Sage"}
        </h4>

        <div className="feedback-content">
          {isLoading ? (
            <span className="thinking-indicator">
              Le sage réfléchit profondément
              <span className="dots">...</span>
            </span>
          ) : (
            feedback ||
            "Je suis Raphaël, le Grand Sage. Je veillerai sur votre apprentissage du Sudoku. Jouez un coup ou demandez un indice."
          )}
        </div>
      </div>
    </div>
  );
};

export default AvatarLlm;
