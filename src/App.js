import React from 'react';
import './App.css';
import Chessboard from 'chessboardjsx';

class App extends React.Component {
  constructor(props) {
    super(props);
    this.state = {
      fen: "",
      score: "",
      explanation: [],
      plans: [],
      hideScore: true,
      picked: false,
      correct: false,
      game: 0,
      games: [],
    };
  }

  componentDidMount() {
    return fetch(process.env.PUBLIC_URL + "/games.json")
      .then((response) => response.json())
      .then((jsonData) => {
        const games = jsonData.games;
        const random = this.getRandomInt(games.length);
        this.setState({
          games: games,
          fen: games[random].fen,
          score: games[random].score,
          explanation: games[random].explanation || [],
          plans: games[random].plans || [],
          game: random,
        });
      })
      .catch((error) => {
        console.error(error);
      });
  }

  getRandomInt(max) {
    return Math.floor(Math.random() * Math.floor(max));
  }

  evaluateChoice(choice) {
    const tempScore = parseInt(this.state.score) / 100;
    let answer;
    if (tempScore < -0.5) {
      answer = -1;
    } else if (tempScore > 0.5) {
      answer = 1;
    } else {
      answer = 0;
    }
    this.setState({
      picked: true,
      correct: choice === answer,
    });
  }

  nextPosition() {
    const random = this.getRandomInt(this.state.games.length);
    this.setState({
      picked: false,
      hideScore: true,
      fen: this.state.games[random].fen,
      score: this.state.games[random].score,
      explanation: this.state.games[random].explanation || [],
      plans: this.state.games[random].plans || [],
      game: random,
    });
  }

  getLichessLink() {
    // Lichess analysis board URL from FEN
    const fen = this.state.fen;
    const encodedFen = fen.replace(/ /g, '_');
    return `https://lichess.org/analysis/${encodedFen}`;
  }

  getEvalLabel() {
    const score = parseInt(this.state.score) / 100;
    if (score > 0.5) return "Why White is better:";
    if (score < -0.5) return "Why Black is better:";
    return "Why the position is equal:";
  }

  render() {
    const displayScore = parseInt(this.state.score) / 100;
    const scoreSign = displayScore > 0 ? "+" : "";

    return (
      <>
        <h1>CHESS POSITIONAL TRAINER</h1>
        <div className="main-layout">
          <div className="left-column">
            <h2>{"#" + this.state.game}</h2>
            <div style={{color: '#ffd54f', fontSize: '1.3rem', fontWeight: 'bold', margin: '0.25rem 0'}}>
              {this.state.fen.length > 0
                ? (this.state.fen.split(" ")[1] === "w" ? "White to move" : "Black to move")
                : ""}
            </div>
            <div className="board">
              <Chessboard
                calcWidth={({ screenWidth }) => Math.min(0.35 * screenWidth, 360)}
                position={this.state.fen}
                draggable={false}
                orientation={
                  this.state.fen.split(" ")[1] === "w" ? "white" : "black"
                }
              />
            </div>

            {this.state.picked ? null : (
              <>
                <h2>Evaluate the position:</h2>
                <div className="buttons">
                  <button
                    className="evalButtons"
                    type="button"
                    onClick={() => this.evaluateChoice(1)}
                  >
                    White is stronger
                  </button>
                  <button
                    className="evalButtons"
                    type="button"
                    onClick={() => this.evaluateChoice(0)}
                  >
                    The position is equal
                  </button>
                  <button
                    className="evalButtons"
                    type="button"
                    onClick={() => this.evaluateChoice(-1)}
                  >
                    Black is stronger
                  </button>
                </div>
              </>
            )}

            {this.state.picked && (
              <>
                <h2 className={this.state.correct ? "correct" : "incorrect"}>
                  {this.state.correct ? "Correct!" : "Incorrect"}
                </h2>
                <p id="score">
                  {"Stockfish evaluation: " + scoreSign + displayScore}
                </p>
                <div className="action-buttons">
                  <a
                    href={this.getLichessLink()}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="lichess-link"
                  >
                    Analyze on Lichess
                  </a>
                  <button
                    type="button"
                    onClick={() => this.nextPosition()}
                  >
                    Next
                  </button>
                </div>
                <p className="fen">{this.state.fen}</p>
              </>
            )}
          </div>

          {this.state.picked && (
            <div className="right-column">
              {this.state.explanation.length > 0 && (
                <div className="explanation">
                  <h3>{this.getEvalLabel()}</h3>
                  <ul>
                    {this.state.explanation.map((item, index) => (
                      <li key={index}>{item}</li>
                    ))}
                  </ul>
                </div>
              )}

              {this.state.plans.length > 0 && (
                <div className="plans">
                  <h3>Suggested plan:</h3>
                  <ul>
                    {this.state.plans.map((plan, index) => (
                      <li key={index}>{plan}</li>
                    ))}
                  </ul>
                </div>
              )}
            </div>
          )}
        </div>
      </>
    );
  }
}

export default App;
